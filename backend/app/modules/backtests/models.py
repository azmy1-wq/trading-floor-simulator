from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Numeric,
    String,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.modules.market.models import Asset


class Backtest(Base):
    """Strategies compared on the same asset, days, starting cash and costs."""

    __tablename__ = "backtests"
    __table_args__ = (CheckConstraint("start_date < end_date", name="period"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"))
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    initial_cash: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    # Costs and risk-free rate at the time of the test: later changes do not alter it.
    settings: Mapped[dict[str, Any]] = mapped_column(JSONB)
    dates: Mapped[list[str]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    asset: Mapped[Asset] = relationship(lazy="joined")
    results: Mapped[list["BacktestResult"]] = relationship(
        order_by="BacktestResult.id", cascade="all, delete-orphan", passive_deletes=True
    )


class BacktestResult(Base):
    __tablename__ = "backtest_results"
    __table_args__ = (UniqueConstraint("backtest_id", "strategy_type"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    backtest_id: Mapped[int] = mapped_column(ForeignKey("backtests.id", ondelete="CASCADE"))
    strategy_type: Mapped[str] = mapped_column(String(40))
    parameters: Mapped[dict[str, Any]] = mapped_column(JSONB)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSONB)
    equity_curve: Mapped[list[float]] = mapped_column(JSONB)
    trades: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
