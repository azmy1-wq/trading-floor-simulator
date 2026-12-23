from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import InvalidValueError, NotFoundError
from app.modules.academy.models import VideoLesson, VideoProgress
from app.modules.academy.schemas import (
    LessonSummary,
    VideoAnswers,
    VideoLessonRead,
    VideoLine,
    VideoMark,
    VideoQuizResult,
    VideoUpdate,
)
from app.modules.audit import service as audit
from app.modules.rewards import service as rewards
from app.modules.users.models import User

# Two right answers out of three.
PASS_SCORE = 0.66


def _state(lesson: VideoLesson, progress: VideoProgress | None) -> dict[str, bool]:
    watched = progress is not None and progress.watched_at is not None
    passed = progress is not None and progress.passed_at is not None
    return {
        "has_video": lesson.video_url is not None,
        "is_watched": watched,
        "is_passed": passed,
        "is_complete": watched and passed,
    }


def list_lessons(session: Session, user: User) -> list[LessonSummary]:
    progress = {
        row.lesson_id: row
        for row in session.scalars(select(VideoProgress).where(VideoProgress.user_id == user.id))
    }
    lessons = session.scalars(
        select(VideoLesson).where(VideoLesson.is_published).order_by(VideoLesson.id)
    )
    return [
        LessonSummary.model_validate(lesson).model_copy(
            update=_state(lesson, progress.get(lesson.id))
        )
        for lesson in lessons
    ]


def get_lesson(session: Session, lesson_id: int) -> VideoLesson:
    lesson = session.get(VideoLesson, lesson_id)
    if lesson is None or not lesson.is_published:
        raise NotFoundError("Unknown lesson.")
    return lesson


def read_lesson(session: Session, user: User, lesson_id: int) -> VideoLessonRead:
    lesson = get_lesson(session, lesson_id)
    progress = session.get(VideoProgress, (user.id, lesson.id))
    return VideoLessonRead.model_validate(lesson).model_copy(
        update={
            **_state(lesson, progress),
            "quiz_score": progress.quiz_score if progress else None,
        }
    )


def _progress(session: Session, user: User, lesson: VideoLesson) -> VideoProgress:
    # Locking the account stops two requests from creating the same row.
    session.get(User, user.id, with_for_update={"of": User})
    progress = session.get(VideoProgress, (user.id, lesson.id), populate_existing=True)
    if progress is None:
        progress = VideoProgress(user_id=user.id, lesson_id=lesson.id)
        session.add(progress)
    return progress


def finish_watching(session: Session, user: User, lesson_id: int) -> None:
    lesson = get_lesson(session, lesson_id)
    progress = _progress(session, user, lesson)
    progress.watched_at = progress.watched_at or datetime.now(UTC)
    rewards.record(session, user, "video", lesson.id, f"Video: {lesson.title}")
    session.commit()


def answer_quiz(
    session: Session, user: User, lesson_id: int, data: VideoAnswers
) -> VideoQuizResult:
    lesson = get_lesson(session, lesson_id)
    if len(data.answers) != len(lesson.questions):
        raise InvalidValueError("Answer every question. If the quiz has changed, reload the page.")
    results = [
        VideoMark(
            chosen=chosen,
            correct=question["correct_option"],
            explanation=question["explanation"],
        )
        for chosen, question in zip(data.answers, lesson.questions, strict=True)
    ]
    score = sum(mark.chosen == mark.correct for mark in results) / len(results)
    passed = score >= PASS_SCORE
    progress = _progress(session, user, lesson)
    progress.quiz_score = max(score, progress.quiz_score or 0)
    if passed:
        progress.passed_at = progress.passed_at or datetime.now(UTC)
        rewards.record(session, user, "video_quiz", lesson.id, f"Quiz: {lesson.title}")
    session.commit()
    return VideoQuizResult(score=score, passed=passed, results=results)


def list_for_admin(session: Session) -> list[VideoLine]:
    return [
        VideoLine.model_validate(lesson)
        for lesson in session.scalars(select(VideoLesson).order_by(VideoLesson.id))
    ]


def update_lesson(
    session: Session, admin: User, lesson_id: int, data: VideoUpdate, ip: str | None
) -> None:
    lesson = session.get(VideoLesson, lesson_id)
    if lesson is None:
        raise NotFoundError("Unknown lesson.")
    before = {"video_url": lesson.video_url, "is_published": lesson.is_published}
    lesson.video_url, lesson.is_published = data.video_url, data.is_published
    audit.record(
        session,
        "video_lesson.changed",
        "video_lesson",
        user_id=admin.id,
        entity_id=lesson.id,
        before=before,
        after=data.model_dump(),
        ip=ip,
    )
    session.commit()
