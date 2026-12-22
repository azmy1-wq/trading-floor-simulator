from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.database import SessionDep
from app.core.permissions import ClientIp, Permission, require
from app.modules.parameters import service
from app.modules.parameters.schemas import ParameterRead, ParameterUpdate
from app.modules.users.models import User

Reader = Annotated[User, Depends(require(Permission.PARAMETERS_READ))]
Manager = Annotated[User, Depends(require(Permission.PARAMETERS_MANAGE))]

router = APIRouter(prefix="/parameters", tags=["parameters"])


@router.get("")
def list_parameters(_: Reader, session: SessionDep) -> list[ParameterRead]:
    return [ParameterRead.model_validate(p) for p in service.list_parameters(session)]


@router.get("/{key}")
def get_parameter(key: str, _: Reader, session: SessionDep) -> ParameterRead:
    return ParameterRead.model_validate(service.get_parameter(session, key))


@router.put("/{key}")
def update_parameter(
    key: str, data: ParameterUpdate, actor: Manager, session: SessionDep, ip: ClientIp
) -> ParameterRead:
    return ParameterRead.model_validate(
        service.update_parameter(session, actor, key, data.value, ip)
    )
