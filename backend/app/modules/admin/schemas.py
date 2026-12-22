from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

Kind = Literal["strategy", "stress", "quote", "scenario", "recommendation"]


class UserCounts(BaseModel):
    total: int
    locked: int
    new_this_week: int
    # Opened or renewed a session during the last seven days.
    seen_this_week: int


class Activity(BaseModel):
    """How often a feature was used. The interface knows what each name means."""

    name: str
    total: int
    this_week: int


class Day(BaseModel):
    day: date
    orders: int
    simulations: int


class ActiveModel(BaseModel):
    name: str
    version: int
    created_at: datetime
    is_synthetic: bool | None


class JobRead(BaseModel):
    id: int
    job_type: str
    status: str
    created_at: datetime
    seconds: float | None
    error: str | None


class Platform(BaseModel):
    worker_is_running: bool
    market_date: date | None
    database_bytes: int
    simulated_assets: int
    assets: int
    waiting_jobs: int
    failed_jobs_this_week: int
    models: list[ActiveModel]
    jobs: list[JobRead]


class Overview(BaseModel):
    users: UserCounts
    activities: list[Activity]
    days: list[Day]
    platform: Platform


class PortfolioResult(BaseModel):
    name: str
    purpose: str
    total_value: float
    total_return: float


class UserPerformance(BaseModel):
    """What a user did. Email and full name stay private."""

    id: int
    username: str
    status: str
    last_seen: datetime | None
    # Personal portfolios together. Empty: no portfolio.
    total_value: float | None
    total_return: float | None
    orders: int
    refused_orders: int
    lessons: int
    quizzes_passed: int
    exercises_passed: int
    portfolios: list[PortfolioResult]


class PerformancePage(BaseModel):
    total: int
    items: list[UserPerformance]


class Detail(BaseModel):
    label: str
    value: str


class ResultRead(BaseModel):
    kind: Kind
    id: int
    username: str
    created_at: datetime
    title: str
    summary: str
    details: list[Detail]


class ResultPage(BaseModel):
    total: int
    items: list[ResultRead]
