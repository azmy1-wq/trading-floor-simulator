from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.errors import ConflictError, InvalidValueError, NotFoundError
from app.modules.audit import service as audit
from app.modules.challenges.models import Challenge, Participant
from app.modules.challenges.schemas import (
    ChallengeDetail,
    ChallengeRead,
    ChallengeWrite,
    RankingLine,
    Status,
)
from app.modules.orders import service as orders
from app.modules.portfolio import service as portfolios
from app.modules.portfolio.models import Portfolio
from app.modules.portfolio.valuation import AssetPrice, holdings_value, load_prices
from app.modules.users.models import User

# Returns that look the same on the screen share the same rank.
DIGITS = 4


def rank(returns: Sequence[float]) -> list[int]:
    """1 for the best. Two equal results share a rank, and the next one is skipped: 1, 1, 3."""
    rounded = [round(value, DIGITS) for value in returns]
    return [1 + sum(other > value for other in rounded) for value in rounded]


def _status(challenge: Challenge, now: datetime) -> Status:
    if challenge.closed_at is not None or now >= challenge.ends_at:
        return "finished"
    return "upcoming" if now < challenge.starts_at else "running"


def _participants(session: Session, challenge_id: int) -> Sequence[Participant]:
    return session.scalars(
        select(Participant)
        .where(Participant.challenge_id == challenge_id)
        .order_by(Participant.joined_at, Participant.user_id)
        .options(joinedload(Participant.user), joinedload(Participant.portfolio))
    ).all()


def _to_read(
    challenge: Challenge, user: User, participants: Sequence[Participant]
) -> ChallengeRead:
    own = next((item for item in participants if item.user_id == user.id), None)
    return ChallengeRead(
        id=challenge.id,
        title=challenge.title,
        description=challenge.description,
        starts_at=challenge.starts_at,
        ends_at=challenge.ends_at,
        status=_status(challenge, datetime.now(UTC)),
        participants=len(participants),
        has_joined=own is not None,
        portfolio_id=own.portfolio_id if own and own.portfolio.archived_at is None else None,
    )


def list_challenges(session: Session, user: User) -> list[ChallengeRead]:
    return [
        _to_read(challenge, user, _participants(session, challenge.id))
        for challenge in session.scalars(
            select(Challenge).order_by(Challenge.ends_at.desc(), Challenge.id.desc()).limit(50)
        )
    ]


def _get(session: Session, challenge_id: int, lock: bool = False) -> Challenge:
    challenge = session.get(
        Challenge, challenge_id, with_for_update=lock or None, populate_existing=True
    )
    if challenge is None:
        raise NotFoundError("Unknown challenge.")
    return challenge


def _current_return(session: Session, portfolio: Portfolio, prices: dict[int, AssetPrice]) -> float:
    value = portfolio.cash_balance + holdings_value(
        portfolios.open_positions(session, portfolio), prices
    )
    return float(value / portfolio.initial_cash - 1)


def read_challenge(session: Session, user: User, challenge_id: int) -> ChallengeDetail:
    challenge = _get(session, challenge_id)
    participants = _participants(session, challenge.id)
    returns: list[float] = []
    if challenge.closed_at is not None:
        returns = [item.final_return or 0.0 for item in participants]
    elif participants:
        prices = load_prices(session, portfolios.get_clock(session).market_date)
        returns = [_current_return(session, item.portfolio, prices) for item in participants]
    lines = [
        RankingLine(
            rank=place,
            username=item.user.username,
            total_return=value,
            is_me=item.user_id == user.id,
        )
        for item, value, place in zip(participants, returns, rank(returns), strict=True)
    ]
    return ChallengeDetail(
        **_to_read(challenge, user, participants).model_dump(),
        ranking=sorted(lines, key=lambda line: (line.rank, line.username)),
    )


def join(session: Session, user: User, challenge_id: int) -> ChallengeDetail:
    # Locking the account stops two requests from opening two portfolios.
    session.get(User, user.id, with_for_update={"of": User})
    challenge = _get(session, challenge_id, lock=True)
    if _status(challenge, datetime.now(UTC)) != "running":
        raise ConflictError("This challenge is not open.")
    if session.get(Participant, (challenge.id, user.id)) is not None:
        raise ConflictError("You already take part in this challenge.")
    portfolio = portfolios.open_portfolio(
        session, user.id, f"Challenge: {challenge.title}", "challenge"
    )
    session.add(Participant(challenge_id=challenge.id, user_id=user.id, portfolio_id=portfolio.id))
    session.commit()
    return read_challenge(session, user, challenge.id)


def close_finished(session: Session) -> None:
    """Called by the worker: store the final ranking, then close the portfolios."""
    due = session.scalars(
        select(Challenge.id).where(
            Challenge.closed_at.is_(None), Challenge.ends_at <= datetime.now(UTC)
        )
    ).all()
    for challenge_id in due:
        challenge = _get(session, challenge_id, lock=True)
        participants = _participants(session, challenge.id)
        returns = []
        if participants:
            prices = load_prices(session, portfolios.get_clock(session).market_date)
            for item in participants:
                portfolio = session.get_one(
                    Portfolio, item.portfolio_id, with_for_update=True, populate_existing=True
                )
                returns.append(_current_return(session, portfolio, prices))
                orders.close_portfolio(session, portfolio)
        for item, value, place in zip(participants, returns, rank(returns), strict=True):
            item.final_return, item.final_rank = value, place
        challenge.closed_at = datetime.now(UTC)
        session.commit()


def save(
    session: Session, admin: User, challenge_id: int | None, data: ChallengeWrite, ip: str | None
) -> ChallengeRead:
    """Create a challenge, or change one that is not over. An earlier end closes it."""
    if challenge_id is None:
        if data.ends_at <= datetime.now(UTC):
            raise InvalidValueError("The end must be in the future.")
        challenge = Challenge(created_by=admin.id)
        session.add(challenge)
    else:
        challenge = _get(session, challenge_id, lock=True)
        if _status(challenge, datetime.now(UTC)) == "finished":
            raise ConflictError("This challenge is over.")
    challenge.title, challenge.description = data.title, data.description
    challenge.starts_at, challenge.ends_at = data.starts_at, data.ends_at
    session.flush()
    audit.record(
        session,
        "challenge.created" if challenge_id is None else "challenge.changed",
        "challenge",
        user_id=admin.id,
        entity_id=challenge.id,
        after={"title": challenge.title, "ends_at": challenge.ends_at.isoformat()},
        ip=ip,
    )
    session.commit()
    return _to_read(challenge, admin, _participants(session, challenge.id))
