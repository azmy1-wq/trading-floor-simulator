from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict

Source = Literal["video", "video_quiz", "course_quiz", "streak"]
ClaimStatus = Literal["pending", "paid", "refused"]


class DayRead(BaseModel):
    day: date
    state: Literal["done", "frozen", "missed", "today", "future"]


class StreakRead(BaseModel):
    current: int
    longest: int
    freezes: int
    is_done_today: bool
    # Monday to Sunday of the current week.
    week: list[DayRead]
    # Days of the next bonus, and its points. Empty after the last one.
    next_bonus_days: int | None
    next_bonus_points: int | None


class LevelRead(BaseModel):
    number: int
    name: str
    points: int
    is_reached: bool


class PointRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    source: Source
    label: str
    points: int
    created_at: datetime


class ClaimRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    amount: float
    status: ClaimStatus
    created_at: datetime
    decided_at: datetime | None


class RewardsRead(BaseModel):
    points: int
    goal: int
    # Promotional demo dollars, credited to the demo card.
    prize: float
    level: int
    levels: list[LevelRead]
    streak: StreakRead
    recent: list[PointRead]
    claim: ClaimRead | None


class ClaimLine(ClaimRead):
    """What administrators see."""

    username: str
    points: int


class ClaimDecision(BaseModel):
    decision: Literal["pay", "refuse"]
