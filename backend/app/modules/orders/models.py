from datetime import datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Numeric,
    String,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.modules.market.models import Asset
from app.modules.portfolio.models import Money, Quantity


class Order(Base):
    __tablename__ = "orders"
    __table_args__ = (
        CheckConstraint("side IN ('buy', 'sell')", name="side"),
        CheckConstraint(
            "order_type IN ('market', 'limit', 'stop_loss', 'take_profit')", name="order_type"
        ),
        CheckConstraint("status IN ('pending', 'filled', 'rejected', 'cancelled')", name="status"),
        CheckConstraint("origin IN ('user', 'agent', 'system')", name="origin"),
        CheckConstraint("quantity > 0", name="quantity"),
        Index("ix_orders_pending", "portfolio_id", postgresql_where=text("status = 'pending'")),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id"), index=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"))
    side: Mapped[str] = mapped_column(String(4))
    order_type: Mapped[str] = mapped_column(String(15))
    quantity: Mapped[Decimal] = mapped_column(Quantity)
    trigger_price: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    status: Mapped[str] = mapped_column(String(15))
    origin: Mapped[str] = mapped_column(String(10))
    # Chosen by the browser: sending the same order twice creates only one.
    idempotency_key: Mapped[UUID] = mapped_column(unique=True)
    market_time: Mapped[datetime] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    asset: Mapped[Asset] = relationship(lazy="joined")
    risk_check: Mapped["RiskCheck | None"] = relationship(lazy="joined")


class RiskCheck(Base):
    """The last check of an order. A waiting order is checked again when it is filled."""

    __tablename__ = "risk_checks"
    __table_args__ = (CheckConstraint("decision IN ('accept', 'warn', 'reject')", name="decision"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), unique=True)
    decision: Mapped[str] = mapped_column(String(10))
    position_share: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))
    class_share: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))
    var_share: Mapped[Decimal | None] = mapped_column(Numeric(12, 6))
    reasons: Mapped[list[Any]] = mapped_column(JSONB)
    checked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Transaction(Base):
    """An executed order. Rows never change."""

    __tablename__ = "transactions"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), unique=True)
    position_id: Mapped[int] = mapped_column(ForeignKey("positions.id"), index=True)
    quantity: Mapped[Decimal] = mapped_column(Quantity)
    price: Mapped[Decimal] = mapped_column(Numeric(18, 6))
    # Quantity x price, plus accrued interest for a bond. Fees are apart.
    amount: Mapped[Decimal] = mapped_column(Money)
    accrued_interest: Mapped[Decimal] = mapped_column(Money)
    fees: Mapped[Decimal] = mapped_column(Money)
    realised_pnl: Mapped[Decimal | None] = mapped_column(Money)
    market_time: Mapped[datetime] = mapped_column(DateTime)
    executed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    order: Mapped[Order] = relationship(lazy="joined")
