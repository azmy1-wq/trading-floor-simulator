from fastapi import APIRouter

from app.core.database import SessionDep
from app.core.permissions import CurrentUser
from app.modules.guide import service
from app.modules.guide.schemas import GuideRead, GuideUpdate, Mission

router = APIRouter(prefix="/guide", tags=["guide"])


@router.get("")
def read_guide(user: CurrentUser, session: SessionDep) -> GuideRead | None:
    """Empty for an account that never met the guide."""
    progress = service.read(session, user)
    return None if progress is None else GuideRead.model_validate(progress)


@router.put("")
def save_guide(data: GuideUpdate, user: CurrentUser, session: SessionDep) -> GuideRead:
    return GuideRead.model_validate(service.save(session, user, data))


@router.post("/medals/{mission}")
def finish_mission(mission: Mission, user: CurrentUser, session: SessionDep) -> GuideRead:
    return GuideRead.model_validate(service.finish_mission(session, user, mission))
