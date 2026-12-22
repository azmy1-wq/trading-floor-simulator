from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.database import SessionDep
from app.core.permissions import Permission, require
from app.modules.backtests import service
from app.modules.backtests.schemas import BacktestRead, BacktestRequest, BacktestSummary
from app.modules.users.models import User

Tester = Annotated[User, Depends(require(Permission.BACKTESTS_USE))]

router = APIRouter(prefix="/backtests", tags=["backtests"])


@router.get("")
def list_backtests(user: Tester, session: SessionDep) -> Sequence[BacktestSummary]:
    return service.list_backtests(session, user)


@router.post("", status_code=201)
def run_backtest(data: BacktestRequest, user: Tester, session: SessionDep) -> BacktestRead:
    """Test the strategies, save the result and return it."""
    return service.run_backtest(session, user, data)


@router.get("/{backtest_id}")
def read_backtest(backtest_id: int, user: Tester, session: SessionDep) -> BacktestRead:
    return service.read_backtest(session, user, backtest_id)


@router.delete("/{backtest_id}", status_code=204)
def delete_backtest(backtest_id: int, user: Tester, session: SessionDep) -> None:
    service.delete_backtest(session, user, backtest_id)
