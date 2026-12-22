from typing import Annotated

from fastapi import APIRouter, Depends, Path

from app.core.database import SessionDep
from app.core.permissions import ClientIp, Permission, require
from app.modules.scenarios import service
from app.modules.scenarios.schemas import (
    RunRead,
    ScenarioEdit,
    ScenarioRead,
    ScenarioWrite,
    Split,
)
from app.modules.users.models import User

Learner = Annotated[User, Depends(require(Permission.LEARNING_USE))]
Teacher = Annotated[User, Depends(require(Permission.LEARNING_MANAGE))]

router = APIRouter(prefix="/scenarios", tags=["market scenarios"])
admin_router = APIRouter(prefix="/admin/scenarios", tags=["market scenarios"])


@router.get("")
def list_scenarios(user: Learner, session: SessionDep) -> list[ScenarioRead]:
    return service.list_scenarios(session, user)


@router.post("/{scenario_id}/runs")
def start(scenario_id: int, user: Learner, session: SessionDep) -> RunRead:
    """Begin a scenario, or continue the one in progress."""
    return service.start(session, user, scenario_id)


@router.get("/runs/{run_id}")
def read_run(run_id: int, user: Learner, session: SessionDep) -> RunRead:
    return service.read_run(session, user, run_id)


@router.put("/runs/{run_id}/weeks/{week}")
def decide(
    run_id: int,
    week: Annotated[int, Path(ge=1)],
    split: Split,
    user: Learner,
    session: SessionDep,
) -> RunRead:
    return service.decide(session, user, run_id, week, split)


@admin_router.get("")
def list_for_edit(_: Teacher, session: SessionDep) -> list[ScenarioEdit]:
    return service.list_for_edit(session)


@admin_router.post("", status_code=201)
def create(data: ScenarioWrite, admin: Teacher, session: SessionDep, ip: ClientIp) -> ScenarioEdit:
    return service.save(session, admin, None, data, ip)


@admin_router.put("/{scenario_id}")
def change(
    scenario_id: int, data: ScenarioWrite, admin: Teacher, session: SessionDep, ip: ClientIp
) -> ScenarioEdit:
    return service.save(session, admin, scenario_id, data, ip)
