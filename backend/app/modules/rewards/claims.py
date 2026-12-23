"""The path of the prize: the user asks, an administrator decides, the card is credited."""

from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.modules.audit import service as audit
from app.modules.rewards import service
from app.modules.rewards.models import RewardClaim, RewardPoint
from app.modules.rewards.payouts import get_provider
from app.modules.rewards.schemas import ClaimLine, ClaimRead
from app.modules.users.models import User


def ask(session: Session, user: User, ip: str | None) -> ClaimRead:
    # Locking the account stops two requests from asking twice.
    session.get(User, user.id, with_for_update={"of": User})
    if service.total_points(session, user.id) < service.GOAL:
        raise ConflictError(f"The prize needs {service.GOAL} points.")
    if session.scalar(
        select(RewardClaim.id).where(
            RewardClaim.user_id == user.id, RewardClaim.status != "refused"
        )
    ):
        raise ConflictError("You have already claimed this prize.")
    claim = RewardClaim(user_id=user.id, amount=service.PRIZE, status="pending")
    session.add(claim)
    session.flush()
    audit.record(
        session, "reward.claimed", "reward_claim", user_id=user.id, entity_id=claim.id, ip=ip
    )
    session.commit()
    return ClaimRead.model_validate(claim)


def list_claims(session: Session) -> list[ClaimLine]:
    points = (
        select(func.coalesce(func.sum(RewardPoint.points), 0))
        .where(RewardPoint.user_id == RewardClaim.user_id)
        .scalar_subquery()
    )
    rows = session.execute(
        select(RewardClaim, User.username, points)
        .join(User, User.id == RewardClaim.user_id)
        .order_by((RewardClaim.status == "pending").desc(), RewardClaim.id.desc())
        .limit(200)
    )
    return [
        ClaimLine(**ClaimRead.model_validate(claim).model_dump(), username=username, points=total)
        for claim, username, total in rows
    ]


def decide(session: Session, admin: User, claim_id: int, pay: bool, ip: str | None) -> None:
    claim = session.get(RewardClaim, claim_id, with_for_update=True)
    if claim is None:
        raise NotFoundError("Unknown claim.")
    if claim.status != "pending":
        raise ConflictError("This claim has already been decided.")
    if pay:
        get_provider().pay(session, claim.user_id, claim.amount, claim.id)
    claim.status = "paid" if pay else "refused"
    claim.decided_at, claim.decided_by = datetime.now(UTC), admin.id
    audit.record(
        session,
        f"reward.{claim.status}",
        "reward_claim",
        user_id=admin.id,
        entity_id=claim.id,
        after={"amount": str(claim.amount), "user": claim.user_id},
        ip=ip,
    )
    session.commit()
