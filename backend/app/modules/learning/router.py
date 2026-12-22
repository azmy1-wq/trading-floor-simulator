from typing import Annotated

from fastapi import APIRouter, Depends
from pydantic import BaseModel

from app.core.database import SessionDep
from app.core.permissions import ClientIp, Permission, require
from app.modules.learning import service
from app.modules.learning.schemas import (
    CourseEdit,
    CourseLine,
    CourseRead,
    CourseWrite,
    ExerciseResult,
    Overview,
    QuizAnswers,
    QuizResult,
)
from app.modules.users.models import User

Learner = Annotated[User, Depends(require(Permission.LEARNING_USE))]
Teacher = Annotated[User, Depends(require(Permission.LEARNING_MANAGE))]

router = APIRouter(prefix="/learning", tags=["learning"])
admin_router = APIRouter(prefix="/admin/learning", tags=["learning content"])


class Started(BaseModel):
    portfolio_id: int


@router.get("")
def read_overview(user: Learner, session: SessionDep) -> Overview:
    return service.read_overview(session, user)


@router.get("/courses/{course_id}")
def read_course(course_id: int, user: Learner, session: SessionDep) -> CourseRead:
    return service.read_course(session, user, course_id)


@router.post("/lessons/{lesson_id}/finish", status_code=204)
def finish_lesson(lesson_id: int, user: Learner, session: SessionDep) -> None:
    service.finish_lesson(session, user, lesson_id)


@router.post("/courses/{course_id}/quiz")
def answer_quiz(
    course_id: int, data: QuizAnswers, user: Learner, session: SessionDep
) -> QuizResult:
    return service.answer_quiz(session, user, course_id, data)


@router.post("/exercises/{exercise_id}/start")
def start_exercise(exercise_id: int, user: Learner, session: SessionDep) -> Started:
    return Started(portfolio_id=service.start_exercise(session, user, exercise_id))


@router.post("/exercises/{exercise_id}/check")
def check_exercise(exercise_id: int, user: Learner, session: SessionDep) -> ExerciseResult:
    return service.check_exercise(session, user, exercise_id)


@router.post("/exercises/{exercise_id}/abandon", status_code=204)
def abandon_exercise(exercise_id: int, user: Learner, session: SessionDep) -> None:
    service.abandon_exercise(session, user, exercise_id)


@admin_router.get("/courses")
def list_courses(_: Teacher, session: SessionDep) -> list[CourseLine]:
    return service.list_courses(session)


@admin_router.get("/courses/{course_id}")
def read_for_edit(course_id: int, _: Teacher, session: SessionDep) -> CourseEdit:
    """With the right answers of the quiz."""
    return service.read_for_edit(session, course_id)


@admin_router.post("/courses", status_code=201)
def create_course(
    data: CourseWrite, admin: Teacher, session: SessionDep, ip: ClientIp
) -> CourseEdit:
    return service.save_course(session, admin, None, data, ip)


@admin_router.put("/courses/{course_id}")
def change_course(
    course_id: int, data: CourseWrite, admin: Teacher, session: SessionDep, ip: ClientIp
) -> CourseEdit:
    return service.save_course(session, admin, course_id, data, ip)
