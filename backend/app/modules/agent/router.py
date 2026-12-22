from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.database import SessionDep
from app.core.permissions import ClientIp, Permission, require
from app.modules.agent import service
from app.modules.agent.schemas import (
    Action,
    AgentPage,
    DecisionDetail,
    DecisionPage,
    RatingWrite,
    Settings,
    TestRead,
)
from app.modules.users.models import User

Trader = Annotated[User, Depends(require(Permission.AGENT_USE))]

router = APIRouter(prefix="/agent", tags=["trading agent"])


@router.get("")
def read_page(user: Trader, session: SessionDep) -> AgentPage:
    return service.read_page(session, user)


@router.post("", status_code=201)
def create(data: Settings, user: Trader, session: SessionDep, ip: ClientIp) -> AgentPage:
    """Open a portfolio for the agent, and start it."""
    return service.create(session, user, data, ip)


@router.put("/settings")
def change_settings(data: Settings, user: Trader, session: SessionDep, ip: ClientIp) -> AgentPage:
    return service.change_settings(session, user, data, ip)


@router.post("/start")
def start(user: Trader, session: SessionDep, ip: ClientIp) -> AgentPage:
    return service.switch(session, user, True, ip)


@router.post("/stop")
def stop(user: Trader, session: SessionDep, ip: ClientIp) -> AgentPage:
    return service.switch(session, user, False, ip)


@router.post("/restart")
def restart(user: Trader, session: SessionDep, ip: ClientIp) -> AgentPage:
    """Archive the portfolio of the agent and give it a new one."""
    return service.restart(session, user, ip)


@router.post("/test")
def test(data: Settings, user: Trader, session: SessionDep) -> TestRead:
    """Play these settings on past prices. Nothing is saved."""
    return service.test(session, user, data)


@router.get("/decisions")
def list_decisions(
    user: Trader,
    session: SessionDep,
    action: Annotated[list[Action] | None, Query()] = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> DecisionPage:
    return service.list_decisions(session, user, action or [], offset, limit)


@router.get("/decisions/{decision_id}")
def read_decision(decision_id: int, user: Trader, session: SessionDep) -> DecisionDetail:
    """A decision with its conditions, its order and the reasons of the model."""
    return service.read_decision(session, user, decision_id)


@router.put("/decisions/{decision_id}/rating", status_code=204)
def rate(decision_id: int, data: RatingWrite, user: Trader, session: SessionDep) -> None:
    service.rate(session, user, decision_id, data.rating)
