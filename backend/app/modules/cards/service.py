"""The demonstration card. No bank and no payment network is behind it."""

from decimal import Decimal
from typing import get_args

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import ConflictError
from app.modules.audit import service as audit
from app.modules.cards import numbers
from app.modules.cards.models import Card, CardEntry
from app.modules.cards.schemas import (
    CardRead,
    CardSecrets,
    CardUpdate,
    EntryRead,
    Merchant,
    Purchase,
)
from app.modules.rewards import service as rewards
from app.modules.users.models import User

FIRST_LIMIT = Decimal(200)
# Lets a new user try the card before the prize.
WELCOME = Decimal(25)
YEARS_VALID = 3


def _get_card(session: Session, user_id: int, lock: bool = False) -> Card:
    """The user's card, created the first time that it is needed."""
    created = session.scalar(
        insert(Card)
        .values(user_id=user_id, monthly_limit=FIRST_LIMIT)
        .on_conflict_do_nothing()
        .returning(Card.user_id)
    )
    if created is not None:
        session.add(
            CardEntry(user_id=user_id, kind="reward", label="Welcome demo credit", amount=WELCOME)
        )
        session.flush()
    return session.get_one(
        Card, user_id, with_for_update=True if lock else None, populate_existing=True
    )


def _balance(session: Session, user_id: int) -> Decimal:
    total = session.scalar(select(func.sum(CardEntry.amount)).where(CardEntry.user_id == user_id))
    return total or Decimal(0)


def _spent_this_month(session: Session, user_id: int) -> Decimal:
    start = rewards.now().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    total = session.scalar(
        select(func.sum(-CardEntry.amount)).where(
            CardEntry.user_id == user_id,
            CardEntry.kind == "purchase",
            CardEntry.created_at >= start,
        )
    )
    return total or Decimal(0)


def read_card(session: Session, user: User) -> CardRead:
    card = _get_card(session, user.id)
    session.commit()
    level = rewards.level_of(rewards.total_points(session, user.id))
    entries = session.scalars(
        select(CardEntry)
        .where(CardEntry.user_id == user.id)
        .order_by(CardEntry.created_at.desc(), CardEntry.id.desc())
        .limit(20)
    )
    opened = card.created_at
    return CardRead(
        holder=user.full_name or user.username,
        last_digits=numbers.card_number(user.id)[-4:],
        expires=f"{opened.month:02}/{(opened.year + YEARS_VALID) % 100:02}",
        tier=rewards.LEVELS[level][0],
        level=level,
        is_frozen=card.is_frozen,
        is_contactless=card.is_contactless,
        monthly_limit=float(card.monthly_limit),
        spent_this_month=float(_spent_this_month(session, user.id)),
        balance=float(_balance(session, user.id)),
        merchants=list(get_args(Merchant)),
        entries=[EntryRead.model_validate(entry) for entry in entries],
    )


def reveal(session: Session, user: User, ip: str | None) -> CardSecrets:
    _get_card(session, user.id)
    audit.record(session, "card.revealed", "card", user_id=user.id, entity_id=user.id, ip=ip)
    session.commit()
    return CardSecrets(
        number=numbers.card_number(user.id), security_code=numbers.security_code(user.id)
    )


def update_card(session: Session, user: User, data: CardUpdate, ip: str | None) -> CardRead:
    card = _get_card(session, user.id, lock=True)
    changes = data.model_dump(exclude_none=True)
    before = {name: str(getattr(card, name)) for name in changes}
    for name, value in changes.items():
        setattr(card, name, value)
    audit.record(
        session,
        "card.updated",
        "card",
        user_id=user.id,
        entity_id=user.id,
        before=before,
        after={name: str(value) for name, value in changes.items()},
        ip=ip,
    )
    session.commit()
    return read_card(session, user)


def buy(session: Session, user: User, data: Purchase) -> CardRead:
    """A simulated purchase, with the checks that an issuer would make."""
    card = _get_card(session, user.id, lock=True)
    if card.is_frozen:
        raise ConflictError("Payment refused: your card is frozen.")
    if _spent_this_month(session, user.id) + data.amount > card.monthly_limit:
        raise ConflictError("Payment refused: it would go above your monthly limit.")
    if data.amount > _balance(session, user.id):
        raise ConflictError("Payment refused: your demo balance is too low.")
    session.add(
        CardEntry(user_id=user.id, kind="purchase", label=data.merchant, amount=-data.amount)
    )
    session.commit()
    return read_card(session, user)


def credit(session: Session, user_id: int, amount: Decimal, label: str) -> None:
    """Add promotional demo dollars, in the caller's transaction."""
    _get_card(session, user_id, lock=True)
    session.add(CardEntry(user_id=user_id, kind="reward", label=label, amount=amount))
