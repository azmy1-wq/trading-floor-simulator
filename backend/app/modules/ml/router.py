from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.database import SessionDep
from app.core.permissions import ClientIp, Permission, require
from app.modules.ml import service
from app.modules.ml.schemas import ModelsRead
from app.modules.users.models import User

Manager = Annotated[User, Depends(require(Permission.MODELS_MANAGE))]

router = APIRouter(
    prefix="/models", tags=["models"], dependencies=[Depends(require(Permission.MARKET_READ))]
)
admin_router = APIRouter(prefix="/admin/models", tags=["model administration"])


@router.get("")
def read_models(session: SessionDep) -> ModelsRead:
    return service.read_models(session)


@admin_router.post("/train", status_code=202)
def request_training(actor: Manager, session: SessionDep, ip: ClientIp) -> None:
    service.request_training(session, actor, ip)


@admin_router.post("/versions/{version_id}/activate", status_code=204)
def activate(version_id: int, actor: Manager, session: SessionDep, ip: ClientIp) -> None:
    service.activate(session, actor, version_id, ip)
