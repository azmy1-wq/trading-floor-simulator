from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.database import SessionDep
from app.core.permissions import ClientIp, CurrentUser, Permission, require
from app.modules.admin import results, statistics
from app.modules.admin.schemas import Kind, Overview, PerformancePage, ResultPage

router = APIRouter(
    prefix="/admin/supervision",
    tags=["supervision"],
    dependencies=[Depends(require(Permission.PLATFORM_SUPERVISE))],
)

Search = Annotated[str, Query(max_length=50)]
Offset = Annotated[int, Query(ge=0, le=100_000)]
Limit = Annotated[int, Query(ge=1, le=100)]


@router.get("")
def read_overview(session: SessionDep) -> Overview:
    return statistics.read_overview(session)


@router.get("/performance")
def list_performance(
    session: SessionDep,
    search: Search = "",
    sort: statistics.Sort = "return",
    offset: Offset = 0,
    limit: Limit = 25,
) -> PerformancePage:
    return statistics.list_performance(session, search, sort, offset, limit)


@router.get("/results")
def list_results(
    session: SessionDep,
    kind: Kind | None = None,
    search: Search = "",
    offset: Offset = 0,
    limit: Limit = 25,
) -> ResultPage:
    """Newest first. `search` looks for a username."""
    return results.list_results(session, kind, search, offset, limit)


@router.delete("/results/{kind}/{result_id}", status_code=204)
def delete_result(
    session: SessionDep, actor: CurrentUser, kind: Kind, result_id: int, ip: ClientIp
) -> None:
    results.delete_result(session, actor, kind, result_id, ip)
