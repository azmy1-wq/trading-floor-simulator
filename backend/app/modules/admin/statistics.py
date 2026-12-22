"""Use of the platform, its state, and the performance of its users."""

from collections import defaultdict
from collections.abc import Callable, Sequence
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal

from sqlalchemy import Date, Select, cast, func, select
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.modules.actuarial.models import InsuranceQuote
from app.modules.admin.schemas import (
    ActiveModel,
    Activity,
    Day,
    JobRead,
    Overview,
    PerformancePage,
    Platform,
    PortfolioResult,
    UserCounts,
    UserPerformance,
)
from app.modules.auth.models import RefreshToken
from app.modules.backtests.models import Backtest
from app.modules.challenges.models import Participant
from app.modules.jobs.models import Job
from app.modules.jobs.service import worker_is_alive
from app.modules.learning.models import ExerciseAttempt, LessonProgress, QuizAttempt
from app.modules.market.models import Asset, MarketClock, PriceBar
from app.modules.market.providers.base import SIMULATED
from app.modules.ml.models import ModelVersion
from app.modules.orders.models import Order
from app.modules.portfolio.models import Portfolio, Position
from app.modules.portfolio.valuation import holdings_value, load_prices
from app.modules.recommendations.models import Recommendation
from app.modules.scenarios.models import ScenarioRun
from app.modules.stress.models import StressTest
from app.modules.users.models import User

WEEK = timedelta(days=7)
DAYS = 14
Sort = Literal["return", "orders", "learning", "name"]


def _activities() -> list[tuple[str, InstrumentedAttribute[Any], list[Any]]]:
    """Name, column that dates the action, and conditions."""
    return [
        ("orders", Order.created_at, [Order.status == "filled"]),
        ("refused_orders", Order.created_at, [Order.status == "rejected"]),
        ("strategy_tests", Backtest.created_at, []),
        ("stress_tests", StressTest.created_at, []),
        ("quotes", InsuranceQuote.created_at, []),
        ("recommendations", Recommendation.created_at, []),
        ("lessons", LessonProgress.completed_at, []),
        ("quizzes_passed", QuizAttempt.created_at, [QuizAttempt.passed]),
        ("scenarios", ScenarioRun.finished_at, [ScenarioRun.finished_at.is_not(None)]),
        ("challenges", Participant.joined_at, []),
    ]


def _per_day(session: Session, column: InstrumentedAttribute[Any], since: date) -> dict[date, int]:
    day = cast(func.timezone("UTC", column), Date)
    return {
        when: count
        for when, count in session.execute(
            select(day, func.count()).where(day >= since).group_by(day)
        )
    }


def _platform(session: Session, week_ago: datetime) -> Platform:
    # The prices of an asset are all real or all simulated.
    simulated = session.scalar(
        select(func.count(PriceBar.asset_id.distinct())).where(PriceBar.source == SIMULATED)
    )
    versions = session.scalars(
        select(ModelVersion).where(ModelVersion.status == "active").order_by(ModelVersion.model_id)
    )
    recent = session.scalars(select(Job).order_by(Job.id.desc()).limit(10))
    return Platform(
        worker_is_running=worker_is_alive(session),
        market_date=session.scalar(select(MarketClock.market_date)),
        database_bytes=session.scalar(select(func.pg_database_size(func.current_database()))) or 0,
        simulated_assets=simulated or 0,
        assets=session.scalar(select(func.count(Asset.id))) or 0,
        waiting_jobs=session.scalar(
            select(func.count(Job.id)).where(Job.status.in_(("queued", "running")))
        )
        or 0,
        failed_jobs_this_week=session.scalar(
            select(func.count(Job.id)).where(Job.status == "failed", Job.created_at >= week_ago)
        )
        or 0,
        models=[
            ActiveModel(
                name=item.model.name,
                version=item.version,
                created_at=item.created_at,
                is_synthetic=item.dataset.is_synthetic if item.dataset else None,
            )
            for item in versions
        ],
        jobs=[
            JobRead(
                id=job.id,
                job_type=job.job_type,
                status=job.status,
                created_at=job.created_at,
                seconds=(job.finished_at - job.started_at).total_seconds()
                if job.finished_at and job.started_at
                else None,
                error=job.error,
            )
            for job in recent
        ],
    )


def read_overview(session: Session) -> Overview:
    now = datetime.now(UTC)
    week_ago = now - WEEK
    exists = User.status != "deleted"
    total, locked, new = session.execute(
        select(
            func.count(),
            func.count().filter(User.status == "locked"),
            func.count().filter(User.created_at >= week_ago),
        ).where(exists)
    ).one()
    seen = session.scalar(
        select(func.count(RefreshToken.user_id.distinct())).where(
            RefreshToken.created_at >= week_ago
        )
    )
    activities = []
    for name, column, conditions in _activities():
        count, recent = session.execute(
            select(func.count(), func.count().filter(column >= week_ago)).where(*conditions)
        ).one()
        activities.append(Activity(name=name, total=count, this_week=recent))

    first = now.date() - timedelta(days=DAYS - 1)
    orders = _per_day(session, Order.created_at, first)
    simulations: dict[date, int] = defaultdict(int)
    for source in (
        Backtest.created_at,
        StressTest.created_at,
        InsuranceQuote.created_at,
        ScenarioRun.created_at,
    ):
        for day, count in _per_day(session, source, first).items():
            simulations[day] += count
    days = [first + timedelta(days=step) for step in range(DAYS)]
    return Overview(
        users=UserCounts(total=total, locked=locked, new_this_week=new, seen_this_week=seen or 0),
        activities=activities,
        days=[
            Day(day=day, orders=orders.get(day, 0), simulations=simulations.get(day, 0))
            for day in days
        ],
        platform=_platform(session, week_ago),
    )


def _counts(session: Session, query: Select[int, int]) -> dict[int, int]:
    return {key: count for key, count in session.execute(query)}


def _results(
    session: Session, user_ids: Sequence[int]
) -> dict[int, list[tuple[Portfolio, PortfolioResult]]]:
    """Every open portfolio at the current price, read in three queries."""
    held: dict[int, list[Position]] = defaultdict(list)
    for position in session.scalars(
        select(Position)
        .join(Portfolio, Portfolio.id == Position.portfolio_id)
        .where(
            Portfolio.archived_at.is_(None),
            Position.closed_at.is_(None),
            Portfolio.user_id.in_(user_ids),
        )
    ).unique():
        held[position.portfolio_id].append(position)
    # Before the first import there is no clock, no price and no portfolio.
    today = session.scalar(select(MarketClock.market_date))
    prices = load_prices(session, today) if today else {}
    found: dict[int, list[tuple[Portfolio, PortfolioResult]]] = defaultdict(list)
    for portfolio in session.scalars(
        select(Portfolio)
        .where(Portfolio.archived_at.is_(None), Portfolio.user_id.in_(user_ids))
        .order_by(Portfolio.id)
    ):
        value = portfolio.cash_balance + holdings_value(held[portfolio.id], prices)
        result = PortfolioResult(
            name=portfolio.name,
            purpose=portfolio.purpose,
            total_value=float(value),
            total_return=float(value / portfolio.initial_cash - 1),
        )
        found[portfolio.user_id].append((portfolio, result))
    return found


SORTS: dict[Sort, Callable[[UserPerformance], tuple[float, str]]] = {
    # Users without a portfolio come last.
    "return": lambda user: (
        float("inf") if user.total_return is None else -user.total_return,
        user.username,
    ),
    "orders": lambda user: (-user.orders, user.username),
    "learning": lambda user: (
        -(user.lessons + user.quizzes_passed + user.exercises_passed),
        user.username,
    ),
    "name": lambda user: (0, user.username),
}


def list_performance(
    session: Session, search: str, sort: Sort, offset: int, limit: int
) -> PerformancePage:
    """Sorted in memory: a value depends on prices, and a class is not a crowd."""
    query = select(User).where(User.status != "deleted")
    if search:
        query = query.where(User.username.icontains(search, autoescape=True))
    users = session.scalars(query).all()
    ids = [user.id for user in users]
    results = _results(session, ids)
    seen = {
        user_id: last
        for user_id, last in session.execute(
            select(RefreshToken.user_id, func.max(RefreshToken.created_at)).group_by(
                RefreshToken.user_id
            )
        )
    }

    def orders(status: str) -> dict[int, int]:
        return _counts(
            session,
            select(Portfolio.user_id, func.count())
            .join(Order, Order.portfolio_id == Portfolio.id)
            .where(Order.status == status, Portfolio.purpose != "agent")
            .group_by(Portfolio.user_id),
        )

    filled, refused = orders("filled"), orders("rejected")
    lessons = _counts(
        session,
        select(LessonProgress.user_id, func.count()).group_by(LessonProgress.user_id),
    )
    quizzes = _counts(
        session,
        select(QuizAttempt.user_id, func.count(QuizAttempt.course_id.distinct()))
        .where(QuizAttempt.passed)
        .group_by(QuizAttempt.user_id),
    )
    exercises = _counts(
        session,
        select(ExerciseAttempt.user_id, func.count(ExerciseAttempt.exercise_id.distinct()))
        .where(ExerciseAttempt.status == "passed")
        .group_by(ExerciseAttempt.user_id),
    )

    items = []
    for user in users:
        own = [pair for pair in results.get(user.id, []) if pair[0].purpose == "personal"]
        value = sum(result.total_value for _, result in own)
        start = sum(float(portfolio.initial_cash) for portfolio, _ in own)
        items.append(
            UserPerformance(
                id=user.id,
                username=user.username,
                status=user.status,
                last_seen=seen.get(user.id),
                total_value=value if own else None,
                total_return=value / start - 1 if own else None,
                orders=filled.get(user.id, 0),
                refused_orders=refused.get(user.id, 0),
                lessons=lessons.get(user.id, 0),
                quizzes_passed=quizzes.get(user.id, 0),
                exercises_passed=exercises.get(user.id, 0),
                portfolios=[result for _, result in results.get(user.id, [])],
            )
        )
    items.sort(key=SORTS[sort])
    return PerformancePage(total=len(items), items=items[offset : offset + limit])
