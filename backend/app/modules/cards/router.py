from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.core.database import SessionDep
from app.core.permissions import ClientIp, Permission, require
from app.modules.cards import service
from app.modules.cards.schemas import CardRead, CardSecrets, CardUpdate, Purchase
from app.modules.users.models import User

Holder = Annotated[User, Depends(require(Permission.LEARNING_USE))]

router = APIRouter(prefix="/card", tags=["demo card"])


@router.get("")
def read_card(user: Holder, session: SessionDep) -> CardRead:
    return service.read_card(session, user)


@router.patch("")
def update_card(data: CardUpdate, user: Holder, session: SessionDep, ip: ClientIp) -> CardRead:
    return service.update_card(session, user, data, ip)


@router.post("/reveal")
def reveal(user: Holder, session: SessionDep, ip: ClientIp, response: Response) -> CardSecrets:
    """The full number. Each reading is written in the audit log."""
    response.headers["Cache-Control"] = "no-store"
    return service.reveal(session, user, ip)


@router.post("/purchases", status_code=201)
def buy(data: Purchase, user: Holder, session: SessionDep) -> CardRead:
    return service.buy(session, user, data)
