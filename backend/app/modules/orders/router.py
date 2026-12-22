from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.database import SessionDep
from app.core.permissions import ClientIp, Permission, require
from app.modules.orders import service
from app.modules.orders.schemas import (
    OrderCreate,
    OrderPreview,
    OrderRead,
    OrderRequest,
    Side,
    TransactionPage,
)
from app.modules.portfolio.schemas import PortfolioRead
from app.modules.portfolio.service import read_portfolio
from app.modules.users.models import User

Trader = Annotated[User, Depends(require(Permission.TRADING_USE))]

router = APIRouter(prefix="/portfolios/{portfolio_id}", tags=["orders"])


@router.post("/orders/preview")
def preview_order(
    portfolio_id: int, data: OrderRequest, user: Trader, session: SessionDep
) -> OrderPreview:
    """Cost and risk of an order, without sending it."""
    return service.preview_order(session, user, portfolio_id, data)


@router.post("/orders", status_code=201)
def place_order(
    portfolio_id: int, data: OrderCreate, user: Trader, session: SessionDep, ip: ClientIp
) -> OrderRead:
    """A refused order is stored too: its status is `rejected`, with the reasons."""
    return service.place_order(session, user, portfolio_id, data, ip)


@router.get("/orders")
def list_orders(
    portfolio_id: int,
    user: Trader,
    session: SessionDep,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> list[OrderRead]:
    return service.list_orders(session, user, portfolio_id, limit)


@router.post("/orders/{order_id}/cancel", status_code=204)
def cancel_order(portfolio_id: int, order_id: int, user: Trader, session: SessionDep) -> None:
    service.cancel_order(session, user, portfolio_id, order_id)


@router.get("/transactions")
def list_transactions(
    portfolio_id: int,
    user: Trader,
    session: SessionDep,
    symbol: str | None = None,
    side: Side | None = None,
    start: date | None = None,
    end: date | None = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 25,
) -> TransactionPage:
    """Dates are market dates, both included."""
    return service.list_transactions(
        session,
        user,
        portfolio_id,
        symbol=symbol,
        side=side,
        start=start,
        end=end,
        offset=offset,
        limit=limit,
    )


@router.post("/reset")
def reset_portfolio(
    portfolio_id: int, user: Trader, session: SessionDep, ip: ClientIp
) -> PortfolioRead:
    """Archive the portfolio and open a new one with the same name."""
    new = service.reset_portfolio(session, user, portfolio_id, ip)
    return read_portfolio(session, user, new.id)
