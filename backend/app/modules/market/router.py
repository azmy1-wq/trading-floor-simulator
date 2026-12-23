from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.database import SessionDep
from app.core.permissions import ClientIp, Permission, require
from app.modules.market import book, service
from app.modules.market.schemas import (
    AssetDetails,
    AssetUpdate,
    BarRead,
    BookRead,
    DataStatus,
    JobRead,
    MarketRead,
    ReplayCommand,
    SeriesRead,
    TickRead,
)
from app.modules.users.models import User

Days = Annotated[int, Query(ge=7, le=2500)]
Manager = Annotated[User, Depends(require(Permission.DATA_MANAGE))]

router = APIRouter(
    prefix="/market", tags=["market"], dependencies=[Depends(require(Permission.MARKET_READ))]
)
# For visitors without an account: prices only, and nothing about users.
public_router = APIRouter(prefix="/public/market", tags=["public market"])
admin_router = APIRouter(prefix="/admin/data", tags=["market data administration"])


@router.get("")
def read_market(session: SessionDep) -> MarketRead:
    return service.read_market(session)


@router.get("/economy")
def read_economy(session: SessionDep, days: Days = 730) -> list[SeriesRead]:
    return service.read_economy(session, days)


@router.get("/assets/{symbol}")
def read_details(symbol: str, session: SessionDep) -> AssetDetails:
    return service.read_details(session, symbol)


@router.get("/assets/{symbol}/bars")
def read_bars(symbol: str, session: SessionDep, days: Days = 365) -> list[BarRead]:
    return service.read_bars(session, symbol, days)


@router.get("/assets/{symbol}/intraday")
def read_intraday(symbol: str, session: SessionDep) -> list[TickRead]:
    return service.read_intraday(session, symbol)


@router.get("/assets/{symbol}/book")
def read_book(symbol: str, session: SessionDep) -> BookRead:
    """A simulated order book and the last steps of the replay."""
    return book.read_book(session, symbol)


@public_router.get("")
def read_public_market(session: SessionDep) -> MarketRead:
    return service.read_market(session)


@public_router.get("/{symbol}/bars")
def read_public_bars(symbol: str, session: SessionDep, days: Days = 365) -> list[BarRead]:
    return service.read_bars(session, symbol, days)


@admin_router.get("")
def read_status(_: Manager, session: SessionDep) -> DataStatus:
    return service.read_status(session)


@admin_router.post("/import", status_code=202)
def request_import(actor: Manager, session: SessionDep, ip: ClientIp) -> JobRead:
    return JobRead.model_validate(service.request_import(session, actor, ip))


@admin_router.post("/replay", status_code=204)
def control_replay(data: ReplayCommand, actor: Manager, session: SessionDep, ip: ClientIp) -> None:
    service.control_replay(session, actor, data.action, ip)


@admin_router.patch("/assets/{asset_id}", status_code=204)
def update_asset(
    asset_id: int, data: AssetUpdate, actor: Manager, session: SessionDep, ip: ClientIp
) -> None:
    service.set_asset_active(session, actor, asset_id, data.is_active, ip)
