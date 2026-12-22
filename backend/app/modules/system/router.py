from fastapi import APIRouter, Response

from app.core.database import SessionDep
from app.modules.system import service
from app.modules.system.schemas import Liveness, Readiness

router = APIRouter(prefix="/health", tags=["system"])


@router.get("/live")
def live() -> Liveness:
    """The process answers."""
    return Liveness()


@router.get("/ready", responses={503: {"model": Readiness}})
def ready(session: SessionDep, response: Response) -> Readiness:
    """The process, the database and the schema are usable."""
    readiness = service.check_readiness(session)
    if readiness.status != "ok":
        response.status_code = 503
    return readiness
