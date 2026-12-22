from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.database import SessionDep
from app.core.permissions import ClientIp, Permission, require
from app.modules.portfolio import service
from app.modules.portfolio.schemas import (
    PerformancePoint,
    PortfolioRead,
    PortfolioSummary,
    PortfolioWrite,
    PositionProtection,
)
from app.modules.users.models import User

Trader = Annotated[User, Depends(require(Permission.TRADING_USE))]

router = APIRouter(prefix="/portfolios", tags=["portfolios"])


@router.get("")
def list_portfolios(user: Trader, session: SessionDep) -> list[PortfolioSummary]:
    return service.list_portfolios(session, user)


@router.post("", status_code=201)
def create_portfolio(
    data: PortfolioWrite, user: Trader, session: SessionDep, ip: ClientIp
) -> PortfolioRead:
    portfolio = service.create_portfolio(session, user, data.name, ip)
    return service.read_portfolio(session, user, portfolio.id)


@router.get("/{portfolio_id}")
def read_portfolio(portfolio_id: int, user: Trader, session: SessionDep) -> PortfolioRead:
    return service.read_portfolio(session, user, portfolio_id)


@router.patch("/{portfolio_id}", status_code=204)
def rename_portfolio(
    portfolio_id: int, data: PortfolioWrite, user: Trader, session: SessionDep
) -> None:
    service.rename_portfolio(session, user, portfolio_id, data.name)


@router.get("/{portfolio_id}/performance")
def read_performance(
    portfolio_id: int, user: Trader, session: SessionDep
) -> list[PerformancePoint]:
    return service.read_performance(session, user, portfolio_id)


@router.put("/{portfolio_id}/positions/{position_id}/protection", status_code=204)
def protect_position(
    portfolio_id: int,
    position_id: int,
    data: PositionProtection,
    user: Trader,
    session: SessionDep,
) -> None:
    service.protect_position(session, user, portfolio_id, position_id, data)
