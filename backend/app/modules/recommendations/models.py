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
    String,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.modules.portfolio.models import Money


class Recommendation(Base):
    """A proposed split of a portfolio. Nothing is traded before the user accepts."""

    __tablename__ = "recommendations"
    __table_args__ = (
        CheckConstraint("profile IN ('cautious', 'balanced', 'bold')", name="profile"),
        CheckConstraint("status IN ('proposed', 'accepted', 'dismissed')", name="status"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id"), index=True)
    # Empty when no model was usable: the split then only looks at the risk.
    model_version_id: Mapped[int | None] = mapped_column(ForeignKey("model_versions.id"))
    profile: Mapped[str] = mapped_column(String(10))
    market_day: Mapped[date] = mapped_column(Date)
    total_value: Mapped[Decimal] = mapped_column(Money)
    # Weights, predictions and trades, see `schemas.Line`.
    lines: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    # Risk of the portfolio before and after.
    measures: Mapped[dict[str, Any]] = mapped_column(JSONB)
    status: Mapped[str] = mapped_column(String(10))
    # What happened to each order, once accepted.
    results: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
