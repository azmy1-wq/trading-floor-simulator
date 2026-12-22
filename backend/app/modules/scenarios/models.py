from datetime import date, datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


class MarketScenario(Base):
    """A situation of the market, played week by week."""

    __tablename__ = "market_scenarios"
    __table_args__ = (
        CheckConstraint("kind IN ('simulated', 'historical')", name="kind"),
        CheckConstraint("(kind = 'simulated') = (weeks IS NOT NULL)", name="weeks"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(150))
    description: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(String(20))
    # Simulated: change of each asset and headline, week by week. See `schemas.Week`.
    weeks: Mapped[list[dict[str, float | str]] | None] = mapped_column(JSONB)
    # Historical: which stored period to look for, `fall` or `rise`.
    pattern: Mapped[str | None] = mapped_column(String(10))
    is_published: Mapped[bool] = mapped_column(Boolean)
    created_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ScenarioRun(Base):
    """One user playing one scenario. The path is copied: later changes do not touch it."""

    __tablename__ = "scenario_runs"
    __table_args__ = (Index("ix_scenario_runs_user_id_scenario_id", "user_id", "scenario_id"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    scenario_id: Mapped[int] = mapped_column(ForeignKey("market_scenarios.id"))
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    # The whole path. The browser only receives the weeks already played.
    weeks: Mapped[list[dict[str, float | str]]] = mapped_column(JSONB)
    # Part of the money in each asset, chosen before each week.
    splits: Mapped[list[dict[str, float]]] = mapped_column(JSONB)
    initial_cash: Mapped[float] = mapped_column(Numeric(18, 2, asdecimal=False))
    cost_rate: Mapped[float] = mapped_column(Numeric(9, 8, asdecimal=False))
    first_day: Mapped[date | None] = mapped_column(Date)
    last_day: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    scenario: Mapped[MarketScenario] = relationship()
