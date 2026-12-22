from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.database import SessionDep
from app.core.permissions import ClientIp, Permission, require
from app.modules.stress import service
from app.modules.stress.schemas import (
    Difference,
    GeneratedShocks,
    Overview,
    ScenarioRead,
    ScenarioWrite,
    Severity,
    TestRead,
    TestRequest,
    TestSummary,
)
from app.modules.users.models import User

Tester = Annotated[User, Depends(require(Permission.STRESS_USE))]

router = APIRouter(prefix="/stress", tags=["stress tests"])


@router.get("")
def read_overview(user: Tester, session: SessionDep) -> Overview:
    """Banks, scenarios, assumptions and model that a test can use."""
    return service.read_overview(session, user)


@router.post("/scenarios", status_code=201)
def create_scenario(
    data: ScenarioWrite, user: Tester, session: SessionDep, ip: ClientIp
) -> ScenarioRead:
    return service.create_scenario(session, user, data, ip)


@router.get("/scenarios/generated")
def generate_shocks(severity: Severity, _: Tester, session: SessionDep) -> GeneratedShocks:
    """Shocks taken from the worst 1 year in 10, 20 or 100 of the data. Nothing is saved."""
    return service.generate_shocks(session, severity)


@router.put("/scenarios/{scenario_id}")
def update_scenario(
    scenario_id: int, data: ScenarioWrite, user: Tester, session: SessionDep, ip: ClientIp
) -> ScenarioRead:
    return service.update_scenario(session, user, scenario_id, data, ip)


@router.delete("/scenarios/{scenario_id}", status_code=204)
def delete_scenario(scenario_id: int, user: Tester, session: SessionDep, ip: ClientIp) -> None:
    service.delete_scenario(session, user, scenario_id, ip)


@router.get("/tests")
def list_tests(user: Tester, session: SessionDep) -> Sequence[TestSummary]:
    return service.list_tests(session, user)


@router.post("/tests", status_code=201)
def run_test(data: TestRequest, user: Tester, session: SessionDep) -> TestRead:
    """Put each bank under each scenario, save the result and return it."""
    return service.run_test(session, user, data)


@router.get("/tests/{test_id}")
def read_test(test_id: int, user: Tester, session: SessionDep) -> TestRead:
    return service.read_test(session, user, test_id)


@router.delete("/tests/{test_id}", status_code=204)
def delete_test(test_id: int, user: Tester, session: SessionDep) -> None:
    service.delete_test(session, user, test_id)


@router.get("/tests/{test_id}/difference")
def explain_difference(
    test_id: int, scenario: str, first: str, second: str, user: Tester, session: SessionDep
) -> Difference:
    """`first` and `second`: the number of a bank, or a category for its average."""
    return service.explain_difference(session, user, test_id, scenario, first, second)
