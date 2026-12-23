from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.database import SessionDep
from app.core.permissions import Permission, require
from app.modules.activity import service
from app.modules.activity.schemas import Activity
from app.modules.users.models import User

Trader = Annotated[User, Depends(require(Permission.TRADING_USE))]

router = APIRouter(prefix="/activity", tags=["activity"])


@router.get("")
def read_activity(
    user: Trader,
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    portfolio_id: int | None = None,
) -> Activity:
    return service.read_activity(session, user, limit, portfolio_id)


@router.post("/seen", status_code=204)
def mark_seen(user: Trader, session: SessionDep) -> None:
    service.mark_seen(session, user)
