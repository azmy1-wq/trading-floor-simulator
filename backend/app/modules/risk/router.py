from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.database import SessionDep
from app.core.permissions import Permission, require
from app.modules.risk import service
from app.modules.risk.schemas import RiskRead
from app.modules.users.models import User

router = APIRouter(prefix="/portfolios/{portfolio_id}", tags=["risk"])


@router.get("/risk")
def read_risk(
    portfolio_id: int,
    user: Annotated[User, Depends(require(Permission.TRADING_USE))],
    session: SessionDep,
) -> RiskRead:
    return service.read_risk(session, user, portfolio_id)
