from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.database import SessionDep
from app.core.permissions import ClientIp, Permission, require
from app.modules.rewards import claims, service
from app.modules.rewards.schemas import ClaimDecision, ClaimLine, ClaimRead, RewardsRead
from app.modules.users.models import User

Learner = Annotated[User, Depends(require(Permission.LEARNING_USE))]
Manager = Annotated[User, Depends(require(Permission.LEARNING_MANAGE))]

router = APIRouter(prefix="/rewards", tags=["rewards"])
admin_router = APIRouter(prefix="/admin/rewards", tags=["reward claims"])


@router.get("")
def read_rewards(user: Learner, session: SessionDep) -> RewardsRead:
    return service.read_rewards(session, user)


@router.post("/claims", status_code=201)
def claim_prize(user: Learner, session: SessionDep, ip: ClientIp) -> ClaimRead:
    """Ask for the prize. It stays pending until an administrator decides."""
    return claims.ask(session, user, ip)


@admin_router.get("/claims")
def list_claims(_: Manager, session: SessionDep) -> list[ClaimLine]:
    return claims.list_claims(session)


@admin_router.post("/claims/{claim_id}", status_code=204)
def decide_claim(
    claim_id: int, data: ClaimDecision, admin: Manager, session: SessionDep, ip: ClientIp
) -> None:
    claims.decide(session, admin, claim_id, data.decision == "pay", ip)
