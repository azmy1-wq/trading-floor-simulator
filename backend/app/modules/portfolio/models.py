from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Numeric,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.modules.market.models import Asset

Money = Numeric(18, 2)
Quantity = Numeric(20, 8)
Share = Numeric(9, 8)


class Portfolio(Base):
    __tablename__ = "portfolios"
    __table_args__ = (
        CheckConstraint("cash_balance >= 0", name="cash_balance"),
        CheckConstraint(
            "purpose IN ('personal', 'exercise', 'challenge', 'agent')", name="purpose"
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    purpose: Mapped[str] = mapped_column(String(20), server_default="personal")
    currency: Mapped[str] = mapped_column(String(3), server_default="USD")
    initial_cash: Mapped[Decimal] = mapped_column(Money)
    cash_balance: Mapped[Decimal] = mapped_column(Money)
    # Risk limits, as shares of the value. Empty: the platform's parameters apply.
    max_position_share: Mapped[Decimal | None] = mapped_column(Share)
    max_class_share: Mapped[Decimal | None] = mapped_column(Share)
    max_daily_var_share: Mapped[Decimal | None] = mapped_column(Share)
    # Last market date processed by the worker. Coupons are paid up to this date.
    valued_on: Mapped[date] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Set when the user resets the portfolio: a new one replaces it.
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Position(Base):
    """What a portfolio holds of one asset, from the first purchase to the last sale."""

    __tablename__ = "positions"
    __table_args__ = (
        CheckConstraint("quantity >= 0", name="quantity"),
        Index(
            "uq_positions_open",
            "portfolio_id",
            "asset_id",
            unique=True,
            postgresql_where=text("closed_at IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id"), index=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"))
    quantity: Mapped[Decimal] = mapped_column(Quantity)
    # Money spent on the quantity still held, fees included. Kept to the cent, so
    # that profits add up exactly. The average cost is cost_basis / quantity.
    cost_basis: Mapped[Decimal] = mapped_column(Money)
    realised_pnl: Mapped[Decimal] = mapped_column(Money, server_default="0")
    stop_loss: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    take_profit: Mapped[Decimal | None] = mapped_column(Numeric(18, 6))
    # Dates and times of the simulated market, in New York.
    opened_at: Mapped[datetime] = mapped_column(DateTime)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime)
    asset: Mapped[Asset] = relationship(lazy="joined")


class CashMovement(Base):
    """The ledger. Its total is always the cash balance. Rows never change."""

    __tablename__ = "cash_movements"
    __table_args__ = (
        CheckConstraint("kind IN ('deposit', 'purchase', 'sale', 'fee', 'coupon')", name="kind"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id"), index=True)
    transaction_id: Mapped[int | None] = mapped_column(ForeignKey("transactions.id"))
    position_id: Mapped[int | None] = mapped_column(ForeignKey("positions.id"))
    kind: Mapped[str] = mapped_column(String(15))
    amount: Mapped[Decimal] = mapped_column(Money)
    market_time: Mapped[datetime] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class PortfolioSnapshot(Base):
    """Value of a portfolio on each market day."""

    __tablename__ = "portfolio_snapshots"

    portfolio_id: Mapped[int] = mapped_column(ForeignKey("portfolios.id"), primary_key=True)
    snapshot_date: Mapped[date] = mapped_column(Date, primary_key=True)
    total_value: Mapped[Decimal] = mapped_column(Money)
    cash: Mapped[Decimal] = mapped_column(Money)
