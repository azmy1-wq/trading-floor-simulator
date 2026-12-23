"""Points, levels and streaks. Other modules report what the user has achieved."""

from collections.abc import Sequence
from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.modules.rewards import streak as streaks
from app.modules.rewards.models import LearningDay, RewardClaim, RewardPoint
from app.modules.rewards.schemas import (
    ClaimRead,
    DayRead,
    LevelRead,
    PointRead,
    RewardsRead,
    Source,
    StreakRead,
)
from app.modules.users.models import User

POINTS: dict[Source, int] = {"video": 20, "video_quiz": 30, "course_quiz": 50}
# Points when a streak reaches a number of days.
STREAK_BONUS = {3: 50, 7: 100, 14: 150, 30: 200}
LEVELS = (
    ("Explorer", 0),
    ("Practitioner", 150),
    ("Specialist", 400),
    ("Strategist", 700),
    ("Master", 1000),
)
GOAL = 1000
PRIZE = Decimal("100.00")


def now() -> datetime:
    """The time on the user's wall: a streak day ends at midnight there."""
    return datetime.now(ZoneInfo(get_settings().time_zone))


def _days(session: Session, user: User) -> Sequence[date]:
    return session.scalars(select(LearningDay.day).where(LearningDay.user_id == user.id)).all()


def _give(session: Session, user: User, source: Source, key: int, label: str, points: int) -> None:
    session.execute(
        insert(RewardPoint)
        .values(user_id=user.id, source=source, source_id=key, label=label[:250], points=points)
        .on_conflict_do_nothing()
    )


def record(session: Session, user: User, source: Source | None, key: int, label: str) -> None:
    """The user has achieved something today. In the caller's transaction.

    Without a source, the day counts for the streak but gives no points.
    """
    today = now().date()
    session.execute(insert(LearningDay).values(user_id=user.id, day=today).on_conflict_do_nothing())
    if source is not None:
        _give(session, user, source, key, label, POINTS[source])
    current = streaks.calculate(_days(session, user), today).current
    for days, points in STREAK_BONUS.items():
        if current >= days:
            _give(session, user, "streak", days, f"Streak of {days} days", points)


def total_points(session: Session, user_id: int) -> int:
    return (
        session.scalar(select(func.sum(RewardPoint.points)).where(RewardPoint.user_id == user_id))
        or 0
    )


def level_of(points: int) -> int:
    return max(number for number, (_, needed) in enumerate(LEVELS) if points >= needed)


def _read_streak(session: Session, user: User) -> StreakRead:
    today = now().date()
    days = set(_days(session, user))
    streak = streaks.calculate(days, today)
    monday = today - timedelta(days=today.weekday())

    def read(day: date) -> DayRead:
        if day in days:
            return DayRead(day=day, state="done")
        if day in streak.frozen:
            return DayRead(day=day, state="frozen")
        if day >= today:
            return DayRead(day=day, state="today" if day == today else "future")
        return DayRead(day=day, state="missed")

    following = next((item for item in STREAK_BONUS.items() if item[0] > streak.longest), None)
    return StreakRead(
        current=streak.current,
        longest=streak.longest,
        freezes=streak.freezes,
        is_done_today=streak.is_done_today,
        week=[read(monday + timedelta(days=day)) for day in range(7)],
        next_bonus_days=following[0] if following else None,
        next_bonus_points=following[1] if following else None,
    )


def read_rewards(session: Session, user: User) -> RewardsRead:
    points = total_points(session, user.id)
    level = level_of(points)
    recent = session.scalars(
        select(RewardPoint)
        .where(RewardPoint.user_id == user.id)
        .order_by(RewardPoint.created_at.desc(), RewardPoint.id.desc())
        .limit(8)
    )
    claim = session.scalars(
        select(RewardClaim)
        .where(RewardClaim.user_id == user.id)
        .order_by(RewardClaim.id.desc())
        .limit(1)
    ).first()
    return RewardsRead(
        points=points,
        goal=GOAL,
        prize=float(PRIZE),
        level=level,
        levels=[
            LevelRead(number=number, name=name, points=needed, is_reached=number <= level)
            for number, (name, needed) in enumerate(LEVELS)
        ],
        streak=_read_streak(session, user),
        recent=[PointRead.model_validate(row) for row in recent],
        claim=ClaimRead.model_validate(claim) if claim else None,
    )
