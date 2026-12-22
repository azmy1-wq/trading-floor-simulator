from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.database import SessionDep
from app.core.permissions import ClientIp, Permission, require
from app.modules.challenges import service
from app.modules.challenges.schemas import ChallengeDetail, ChallengeRead, ChallengeWrite
from app.modules.users.models import User

Learner = Annotated[User, Depends(require(Permission.LEARNING_USE))]
Teacher = Annotated[User, Depends(require(Permission.LEARNING_MANAGE))]

router = APIRouter(prefix="/challenges", tags=["challenges"])
admin_router = APIRouter(prefix="/admin/challenges", tags=["challenges"])


@router.get("")
def list_challenges(user: Learner, session: SessionDep) -> list[ChallengeRead]:
    return service.list_challenges(session, user)


@router.get("/{challenge_id}")
def read_challenge(challenge_id: int, user: Learner, session: SessionDep) -> ChallengeDetail:
    """With the ranking. Other participants are known by their username only."""
    return service.read_challenge(session, user, challenge_id)


@router.post("/{challenge_id}/join", status_code=201)
def join(challenge_id: int, user: Learner, session: SessionDep) -> ChallengeDetail:
    return service.join(session, user, challenge_id)


@admin_router.post("", status_code=201)
def create(
    data: ChallengeWrite, admin: Teacher, session: SessionDep, ip: ClientIp
) -> ChallengeRead:
    return service.save(session, admin, None, data, ip)


@admin_router.put("/{challenge_id}")
def change(
    challenge_id: int, data: ChallengeWrite, admin: Teacher, session: SessionDep, ip: ClientIp
) -> ChallengeRead:
    return service.save(session, admin, challenge_id, data, ip)
