"""The interactive guide: what is saved so that it resumes on any device."""

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.modules.guide.models import GuideProgress
from app.modules.guide.schemas import GuideUpdate, Language, Mission, Trader
from app.modules.users.models import User


def read(session: Session, user: User) -> GuideProgress | None:
    return session.get(GuideProgress, user.id)


def _get_or_add(session: Session, user: User) -> GuideProgress:
    # Two devices may write the first row at the same moment.
    session.execute(
        insert(GuideProgress).values(user_id=user.id, status="waiting").on_conflict_do_nothing()
    )
    return session.get_one(GuideProgress, user.id, with_for_update=True, populate_existing=True)


def begin(
    session: Session, user: User, *, starts: bool, language: Language, trader: Trader
) -> None:
    """Prepare the guide of a new account. In the caller's transaction."""
    progress = _get_or_add(session, user)
    progress.status = "active" if starts else "waiting"
    progress.language, progress.trader = language, trader


def save(session: Session, user: User, data: GuideUpdate) -> GuideProgress:
    progress = _get_or_add(session, user)
    progress.status, progress.language = data.status, data.language
    progress.mission = data.mission
    # A step means nothing outside its mission.
    progress.step = data.step if data.mission else None
    session.commit()
    session.refresh(progress)
    return progress


def finish_mission(session: Session, user: User, mission: Mission) -> GuideProgress:
    """Give the medal once, and go back to the map. Medals give no points."""
    progress = _get_or_add(session, user)
    if mission not in progress.medals:
        progress.medals = [*progress.medals, mission]
    progress.status, progress.mission, progress.step = "active", None, None
    session.commit()
    session.refresh(progress)
    return progress
