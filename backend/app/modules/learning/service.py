from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, selectinload

from app.core.errors import ConflictError, InvalidValueError, NotFoundError
from app.modules.audit import service as audit
from app.modules.learning import grading
from app.modules.learning.models import (
    Course,
    Exercise,
    ExerciseAttempt,
    Lesson,
    LessonProgress,
    Question,
    QuizAttempt,
)
from app.modules.learning.schemas import (
    AnswerResult,
    CourseEdit,
    CourseLine,
    CourseRead,
    CourseSummary,
    CourseWrite,
    ExerciseRead,
    ExerciseResult,
    LessonRead,
    Overview,
    Progress,
    QuestionRead,
    QuizAnswers,
    QuizResult,
    Rule,
)
from app.modules.orders import service as orders
from app.modules.portfolio import service as portfolios
from app.modules.portfolio.valuation import load_prices
from app.modules.rewards import service as rewards
from app.modules.risk import service as risk
from app.modules.users.models import User

PARTS = (
    selectinload(Course.lessons),
    selectinload(Course.questions),
    selectinload(Course.exercise),
)


def _published(session: Session) -> Sequence[Course]:
    return session.scalars(
        select(Course).where(Course.is_published).order_by(Course.id).options(*PARTS)
    ).all()


def _get_course(session: Session, course_id: int, published: bool = True) -> Course:
    course = session.get(Course, course_id, options=PARTS)
    if course is None or (published and not course.is_published):
        raise NotFoundError("Unknown course.")
    return course


def _summarise(session: Session, user: User, courses: Sequence[Course]) -> list[CourseSummary]:
    done = set(
        session.scalars(select(LessonProgress.lesson_id).where(LessonProgress.user_id == user.id))
    )
    scores = {
        course_id: (score, passed)
        for course_id, score, passed in session.execute(
            select(
                QuizAttempt.course_id, func.max(QuizAttempt.score), func.bool_or(QuizAttempt.passed)
            )
            .where(QuizAttempt.user_id == user.id)
            .group_by(QuizAttempt.course_id)
        )
    }
    exercises = set(
        session.scalars(
            select(ExerciseAttempt.exercise_id).where(
                ExerciseAttempt.user_id == user.id, ExerciseAttempt.status == "passed"
            )
        )
    )
    result = []
    for course in courses:
        score, passed = scores.get(course.id, (None, False))
        result.append(
            CourseSummary.model_validate(
                {
                    "id": course.id,
                    "title": course.title,
                    "summary": course.summary,
                    "level": course.level,
                    "topic": course.topic,
                    "lessons": len(course.lessons),
                    "lessons_done": sum(lesson.id in done for lesson in course.lessons),
                    "has_quiz": bool(course.questions),
                    "quiz_score": score,
                    "quiz_passed": passed,
                    "has_exercise": course.exercise is not None,
                    "exercise_passed": course.exercise is not None
                    and course.exercise.id in exercises,
                }
            )
        )
    return result


def _is_finished(course: CourseSummary) -> bool:
    return (
        course.lessons_done == course.lessons
        and (course.quiz_passed or not course.has_quiz)
        and (course.exercise_passed or not course.has_exercise)
    )


def read_overview(session: Session, user: User) -> Overview:
    courses = _summarise(session, user, _published(session))
    # Courses have two levels: the higher one suits advanced users.
    suited = "professional" if user.experience_level == "advanced" else "beginner"
    # Sorting keeps the order of the courses inside each level.
    following = sorted(
        (course for course in courses if not _is_finished(course)),
        key=lambda course: course.level != suited,
    )
    return Overview(
        progress=Progress(
            lessons=sum(course.lessons for course in courses),
            lessons_done=sum(course.lessons_done for course in courses),
            quizzes=sum(course.has_quiz for course in courses),
            quizzes_passed=sum(course.has_quiz and course.quiz_passed for course in courses),
            exercises=sum(course.has_exercise for course in courses),
            exercises_passed=sum(course.exercise_passed for course in courses),
            next_course_id=following[0].id if following else None,
        ),
        courses=courses,
    )


def _open_attempt(
    session: Session, user: User, exercise_id: int, lock: bool = False
) -> ExerciseAttempt | None:
    query = select(ExerciseAttempt).where(
        ExerciseAttempt.user_id == user.id,
        ExerciseAttempt.exercise_id == exercise_id,
        ExerciseAttempt.status == "open",
    )
    return session.scalar(query.with_for_update() if lock else query)


def read_course(session: Session, user: User, course_id: int) -> CourseRead:
    course = _get_course(session, course_id)
    summary = _summarise(session, user, [course])[0]
    done = set(
        session.scalars(select(LessonProgress.lesson_id).where(LessonProgress.user_id == user.id))
    )
    exercise = None
    if course.exercise is not None:
        attempt = _open_attempt(session, user, course.exercise.id)
        exercise = ExerciseRead(
            id=course.exercise.id,
            title=course.exercise.title,
            instructions=course.exercise.instructions,
            rules=[Rule.model_validate(rule) for rule in course.exercise.rules],
            portfolio_id=attempt.portfolio_id if attempt else None,
        )
    lessons = [LessonRead.model_validate(lesson) for lesson in course.lessons]
    for lesson in lessons:
        lesson.is_done = lesson.id in done
    return CourseRead(
        **summary.model_dump(),
        lesson_list=lessons,
        questions=[QuestionRead.model_validate(question) for question in course.questions],
        exercise=exercise,
        pass_score=grading.PASS_SCORE,
    )


def finish_lesson(session: Session, user: User, lesson_id: int) -> None:
    lesson = session.get(Lesson, lesson_id)
    if lesson is None:
        raise NotFoundError("Unknown lesson.")
    _get_course(session, lesson.course_id)
    session.execute(
        insert(LessonProgress).values(user_id=user.id, lesson_id=lesson.id).on_conflict_do_nothing()
    )
    # The day counts for the streak. The points come with the quiz.
    rewards.record(session, user, None, lesson.id, lesson.title)
    session.commit()


def answer_quiz(session: Session, user: User, course_id: int, data: QuizAnswers) -> QuizResult:
    """Mark the answers here: the browser learns the right ones only afterwards."""
    course = _get_course(session, course_id)
    questions = {question.id: question for question in course.questions}
    if not questions or data.answers.keys() != questions.keys():
        raise InvalidValueError("Answer every question. If the quiz has changed, reload the page.")
    results = [
        AnswerResult(
            question_id=question.id,
            chosen=data.answers[question.id],
            correct=question.correct_option,
            explanation=question.explanation,
        )
        for question in course.questions
    ]
    score = sum(result.chosen == result.correct for result in results) / len(results)
    passed = score >= grading.PASS_SCORE
    session.add(
        QuizAttempt(
            course_id=course.id,
            user_id=user.id,
            answers={str(question): option for question, option in data.answers.items()},
            score=score,
            passed=passed,
        )
    )
    if passed:
        rewards.record(session, user, "course_quiz", course.id, f"Course quiz: {course.title}")
    session.commit()
    return QuizResult(score=score, passed=passed, results=results)


# Exercises.


def _get_exercise(session: Session, exercise_id: int) -> Exercise:
    exercise = session.get(Exercise, exercise_id)
    if exercise is None:
        raise NotFoundError("Unknown exercise.")
    _get_course(session, exercise.course_id)
    return exercise


def start_exercise(session: Session, user: User, exercise_id: int) -> int:
    """Open a portfolio for this exercise. Returns the one in progress if there is one."""
    # Locking the account stops two requests from opening two portfolios.
    session.get(User, user.id, with_for_update={"of": User})
    exercise = _get_exercise(session, exercise_id)
    attempt = _open_attempt(session, user, exercise.id)
    if attempt is None:
        name = f"Exercise: {exercise.title}"[:100]
        portfolio = portfolios.open_portfolio(session, user.id, name, "exercise")
        attempt = ExerciseAttempt(
            exercise_id=exercise.id, user_id=user.id, portfolio_id=portfolio.id, status="open"
        )
        session.add(attempt)
    session.commit()
    return attempt.portfolio_id


def _finish(session: Session, user: User, attempt: ExerciseAttempt, status: str) -> None:
    portfolio = portfolios.get_portfolio(session, user, attempt.portfolio_id, lock=True)
    orders.close_portfolio(session, portfolio)
    attempt.status = status
    attempt.finished_at = datetime.now(UTC)


def _get_attempt(session: Session, user: User, exercise_id: int) -> ExerciseAttempt:
    attempt = _open_attempt(session, user, exercise_id, lock=True)
    if attempt is None:
        raise ConflictError("Start this exercise first.")
    return attempt


def check_exercise(session: Session, user: User, exercise_id: int) -> ExerciseResult:
    """Grade the portfolio as it is now. When every rule is met, it closes."""
    exercise = _get_exercise(session, exercise_id)
    attempt = _get_attempt(session, user, exercise_id)
    portfolio = portfolios.get_portfolio(session, user, attempt.portfolio_id, lock=True)
    prices = load_prices(session, portfolios.get_clock(session).market_date)
    positions = portfolios.open_positions(session, portfolio)
    holdings = [
        grading.Holding(
            asset_class=prices[position.asset_id].asset_class,
            value=float(prices[position.asset_id].value(position.quantity)),
            is_protected=position.stop_loss is not None,
        )
        for position in positions
    ]
    measured = risk.read_risk(session, user, portfolio.id).value_at_risk_share
    results = grading.grade(
        [Rule.model_validate(rule) for rule in exercise.rules],
        grading.Work(
            holdings=holdings,
            total=float(portfolio.cash_balance) + sum(holding.value for holding in holdings),
            value_at_risk=measured,
        ),
    )
    passed = all(result.met for result in results)
    if passed:
        _finish(session, user, attempt, "passed")
    session.commit()
    return ExerciseResult(passed=passed, results=results)


def abandon_exercise(session: Session, user: User, exercise_id: int) -> None:
    _finish(session, user, _get_attempt(session, user, exercise_id), "abandoned")
    session.commit()


# What an administrator does.


def list_courses(session: Session) -> list[CourseLine]:
    return [
        CourseLine.model_validate(course)
        for course in session.scalars(select(Course).order_by(Course.id))
    ]


def read_for_edit(session: Session, course_id: int) -> CourseEdit:
    return CourseEdit.model_validate(_get_course(session, course_id, published=False))


def _write(session: Session, course: Course, data: CourseWrite) -> None:
    course.title, course.summary = data.title, data.summary
    course.level, course.topic, course.is_published = data.level, data.topic, data.is_published
    lessons = {lesson.id: lesson for lesson in course.lessons}
    kept = []
    for position, item in enumerate(data.lessons):
        # A known lesson keeps its id, and so the progress of the users.
        lesson = lessons.pop(item.id, None) if item.id else None
        lesson = lesson or Lesson()
        lesson.position, lesson.title = position, item.title
        lesson.content, lesson.widget = item.content, item.widget
        kept.append(lesson)
    course.lessons = kept
    known = {question.id: question for question in course.questions}
    asked = []
    for position, entry in enumerate(data.questions):
        question = known.pop(entry.id, None) if entry.id else None
        question = question or Question()
        question.position, question.question = position, entry.question
        question.options, question.correct_option = list(entry.options), entry.correct_option
        question.explanation = entry.explanation
        asked.append(question)
    course.questions = asked
    if data.exercise is not None:
        exercise = course.exercise or Exercise()
        exercise.title, exercise.instructions = data.exercise.title, data.exercise.instructions
        exercise.rules = [rule.model_dump() for rule in data.exercise.rules]
        course.exercise = exercise
    elif course.exercise is not None:
        if session.scalar(
            select(ExerciseAttempt.id)
            .where(ExerciseAttempt.exercise_id == course.exercise.id)
            .limit(1)
        ):
            raise ConflictError("Users have already done this exercise. Change it instead.")
        session.delete(course.exercise)


def save_course(
    session: Session, admin: User, course_id: int | None, data: CourseWrite, ip: str | None
) -> CourseEdit:
    if course_id is None:
        course = Course(created_by=admin.id)
        session.add(course)
    else:
        course = _get_course(session, course_id, published=False)
    _write(session, course, data)
    session.flush()
    audit.record(
        session,
        "course.created" if course_id is None else "course.changed",
        "course",
        user_id=admin.id,
        entity_id=course.id,
        after={"title": course.title, "is_published": course.is_published},
        ip=ip,
    )
    session.commit()
    session.expire_all()
    return read_for_edit(session, course.id)
