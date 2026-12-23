from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.database import SessionDep
from app.core.permissions import ClientIp, CurrentUser, Permission, require
from app.modules.orders import intraday
from app.modules.portfolio import service
from app.modules.portfolio.schemas import (
    Deposit,
    IntradayPoint,
    PerformancePoint,
    PortfolioCreate,
    PortfolioRead,
    PortfolioSummary,
    PortfolioWrite,
    PositionProtection,
)
from app.modules.users.models import User
from app.modules.users.schemas import CapitalLimits, Onboarding, ProfileRead
from app.modules.users.service import to_profile

Trader = Annotated[User, Depends(require(Permission.TRADING_USE))]

router = APIRouter(prefix="/portfolios", tags=["portfolios"])
onboarding_router = APIRouter(prefix="/onboarding", tags=["onboarding"])


@onboarding_router.get("")
def read_limits(_: CurrentUser, session: SessionDep) -> CapitalLimits:
    return service.capital_limits(session)


@onboarding_router.post("")
def finish_onboarding(
    data: Onboarding, user: CurrentUser, session: SessionDep, ip: ClientIp
) -> ProfileRead:
    return to_profile(service.finish_onboarding(session, user, data, ip))


@router.get("")
def list_portfolios(user: Trader, session: SessionDep) -> list[PortfolioSummary]:
    return service.list_portfolios(session, user)


@router.post("", status_code=201)
def create_portfolio(
    data: PortfolioCreate, user: Trader, session: SessionDep, ip: ClientIp
) -> PortfolioRead:
    portfolio = service.create_portfolio(session, user, data.name, ip, data.initial_cash)
    return service.read_portfolio(session, user, portfolio.id)


@router.get("/{portfolio_id}")
def read_portfolio(portfolio_id: int, user: Trader, session: SessionDep) -> PortfolioRead:
    return service.read_portfolio(session, user, portfolio_id)


@router.patch("/{portfolio_id}", status_code=204)
def rename_portfolio(
    portfolio_id: int, data: PortfolioWrite, user: Trader, session: SessionDep
) -> None:
    service.rename_portfolio(session, user, portfolio_id, data.name)


@router.post("/{portfolio_id}/deposits", status_code=204)
def deposit(
    portfolio_id: int, data: Deposit, user: Trader, session: SessionDep, ip: ClientIp
) -> None:
    """Virtual cash. No payment takes place."""
    service.deposit(session, user, portfolio_id, data.amount, ip)


@router.get("/{portfolio_id}/performance")
def read_performance(
    portfolio_id: int, user: Trader, session: SessionDep
) -> list[PerformancePoint]:
    return service.read_performance(session, user, portfolio_id)


@router.get("/{portfolio_id}/intraday")
def read_intraday(portfolio_id: int, user: Trader, session: SessionDep) -> list[IntradayPoint]:
    """The last market session. Rebuilt from the ledger and the replayed prices."""
    return intraday.read_intraday(session, user, portfolio_id)


@router.put("/{portfolio_id}/positions/{position_id}/protection", status_code=204)
def protect_position(
    portfolio_id: int,
    position_id: int,
    data: PositionProtection,
    user: Trader,
    session: SessionDep,
) -> None:
    service.protect_position(session, user, portfolio_id, position_id, data)
