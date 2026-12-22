from fastapi import APIRouter

from app.core.database import SessionDep
from app.modules.parameters import service
from app.modules.parameters.schemas import ParameterRead

# Read-only until phase D1 adds sign-in and the administrator role.
router = APIRouter(prefix="/parameters", tags=["parameters"])


@router.get("")
def list_parameters(session: SessionDep) -> list[ParameterRead]:
    return [ParameterRead.model_validate(p) for p in service.list_parameters(session)]


@router.get("/{key}")
def get_parameter(key: str, session: SessionDep) -> ParameterRead:
    return ParameterRead.model_validate(service.get_parameter(session, key))
