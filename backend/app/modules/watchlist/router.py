from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.database import SessionDep
from app.core.permissions import Permission, require
from app.modules.users.models import User
from app.modules.watchlist import service

Reader = Annotated[User, Depends(require(Permission.MARKET_READ))]

router = APIRouter(prefix="/watchlist", tags=["watchlist"])


@router.get("")
def list_symbols(user: Reader, session: SessionDep) -> list[str]:
    return service.list_symbols(session, user)


@router.put("/{symbol}")
def add(symbol: str, user: Reader, session: SessionDep) -> list[str]:
    return service.add(session, user, symbol)


@router.delete("/{symbol}")
def remove(symbol: str, user: Reader, session: SessionDep) -> list[str]:
    return service.remove(session, user, symbol)
