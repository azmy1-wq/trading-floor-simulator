from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.database import SessionDep
from app.core.permissions import Permission, require
from app.modules.audit import service
from app.modules.audit.schemas import AuditEntry

router = APIRouter(
    prefix="/audit", tags=["audit"], dependencies=[Depends(require(Permission.AUDIT_READ))]
)


@router.get("")
def list_entries(
    session: SessionDep,
    before_id: int | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[AuditEntry]:
    """Newest first. Pass the last id received to read older entries."""
    return service.list_entries(session, before_id, limit)
