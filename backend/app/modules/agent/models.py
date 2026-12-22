from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Identity,
    Index,
    SmallInteger,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.modules.market.models import Asset
from app.modules.orders.models import Order
from app.modules.portfolio.models import Portfolio


class Agent(Base):
    """An agent and its portfolio. Starting again archives the portfolio and creates another."""

    __tablename__ = "agents"
    __table_args__ = (CheckConstraint("status IN ('running', 'stopped')", name="status"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id"), unique=True)
    status: Mapped[str] = mapped_column(String(10))
    settings: Mapped[dict[str, Any]] = mapped_column(JSONB)
    # Last market day on which the agent decided.
    last_day: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    portfolio: Mapped[Portfolio] = relationship()


class AgentDecision(Base):
    """One asset on one market day, with every condition that was checked."""

    __tablename__ = "agent_decisions"
    __table_args__ = (
        CheckConstraint("action IN ('buy', 'sell', 'hold')", name="action"),
        CheckConstraint("user_rating BETWEEN 1 AND 5", name="user_rating"),
        Index("ix_agent_decisions_agent_id_day", "agent_id", "day"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    agent_id: Mapped[int] = mapped_column(ForeignKey("agents.id"))
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"))
    prediction_id: Mapped[int | None] = mapped_column(ForeignKey("predictions.id"))
    order_id: Mapped[int | None] = mapped_column(ForeignKey("orders.id"), unique=True)
    day: Mapped[date] = mapped_column(Date)
    action: Mapped[str] = mapped_column(String(4))
    regime: Mapped[str] = mapped_column(String(10))
    strategy: Mapped[str] = mapped_column(String(10))
    probability: Mapped[float] = mapped_column(Float)
    usual: Mapped[float] = mapped_column(Float)
    checks: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    user_rating: Mapped[int | None] = mapped_column(SmallInteger)
    asset: Mapped[Asset] = relationship(lazy="joined")
    order: Mapped[Order | None] = relationship()
