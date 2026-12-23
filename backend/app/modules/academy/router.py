from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.database import SessionDep
from app.core.permissions import ClientIp, Permission, require
from app.modules.academy import service
from app.modules.academy.schemas import (
    LessonSummary,
    VideoAnswers,
    VideoLessonRead,
    VideoLine,
    VideoQuizResult,
    VideoUpdate,
)
from app.modules.users.models import User

Learner = Annotated[User, Depends(require(Permission.LEARNING_USE))]
Teacher = Annotated[User, Depends(require(Permission.LEARNING_MANAGE))]

router = APIRouter(prefix="/academy", tags=["video lessons"])
admin_router = APIRouter(prefix="/admin/academy", tags=["video lesson content"])


@router.get("/lessons")
def list_lessons(user: Learner, session: SessionDep) -> list[LessonSummary]:
    return service.list_lessons(session, user)


@router.get("/lessons/{lesson_id}")
def read_lesson(lesson_id: int, user: Learner, session: SessionDep) -> VideoLessonRead:
    return service.read_lesson(session, user, lesson_id)


@router.post("/lessons/{lesson_id}/watched", status_code=204)
def finish_watching(lesson_id: int, user: Learner, session: SessionDep) -> None:
    service.finish_watching(session, user, lesson_id)


@router.post("/lessons/{lesson_id}/quiz")
def answer_quiz(
    lesson_id: int, data: VideoAnswers, user: Learner, session: SessionDep
) -> VideoQuizResult:
    return service.answer_quiz(session, user, lesson_id, data)


@admin_router.get("/lessons")
def list_for_admin(_: Teacher, session: SessionDep) -> list[VideoLine]:
    return service.list_for_admin(session)


@admin_router.put("/lessons/{lesson_id}", status_code=204)
def update_lesson(
    lesson_id: int, data: VideoUpdate, admin: Teacher, session: SessionDep, ip: ClientIp
) -> None:
    service.update_lesson(session, admin, lesson_id, data, ip)
