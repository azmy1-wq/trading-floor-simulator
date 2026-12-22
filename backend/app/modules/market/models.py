from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Numeric,
    SmallInteger,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

Price = Numeric(18, 6)
Amount = Numeric(24, 2)


class Asset(Base):
    __tablename__ = "assets"
    __table_args__ = (
        CheckConstraint(
            "asset_class IN ('stock', 'bond', 'commodity', 'currency')", name="asset_class"
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    symbol: Mapped[str] = mapped_column(String(30), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    asset_class: Mapped[str] = mapped_column(String(20))
    sector: Mapped[str | None] = mapped_column(String(80))
    currency: Mapped[str] = mapped_column(String(3))
    unit: Mapped[str] = mapped_column(String(40))
    # Name of the asset at the data provider. Empty for bonds, which are calculated.
    provider_symbol: Mapped[str | None] = mapped_column(String(30))
    is_active: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    bond: Mapped["BondDetails | None"] = relationship(lazy="joined")


class BondDetails(Base):
    __tablename__ = "bond_details"

    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"), primary_key=True)
    issuer: Mapped[str] = mapped_column(String(200))
    face_value: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    coupon_rate: Mapped[Decimal] = mapped_column(Numeric(8, 5))
    coupon_frequency: Mapped[int] = mapped_column(SmallInteger)
    issue_date: Mapped[date] = mapped_column(Date)
    maturity_date: Mapped[date] = mapped_column(Date)


class PriceBar(Base):
    """One trading day of one asset."""

    __tablename__ = "price_bars"

    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"), primary_key=True)
    bar_date: Mapped[date] = mapped_column(Date, primary_key=True)
    open: Mapped[Decimal] = mapped_column(Price)
    high: Mapped[Decimal] = mapped_column(Price)
    low: Mapped[Decimal] = mapped_column(Price)
    close: Mapped[Decimal] = mapped_column(Price)
    adjusted_close: Mapped[Decimal] = mapped_column(Price)
    volume: Mapped[Decimal | None] = mapped_column(Numeric(24, 4))
    source: Mapped[str] = mapped_column(String(40))


class LatestQuote(Base):
    """The current price in the simulation, and the day so far."""

    __tablename__ = "latest_quotes"

    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"), primary_key=True)
    price: Mapped[Decimal] = mapped_column(Price)
    previous_close: Mapped[Decimal | None] = mapped_column(Price)
    day_open: Mapped[Decimal] = mapped_column(Price)
    day_high: Mapped[Decimal] = mapped_column(Price)
    day_low: Mapped[Decimal] = mapped_column(Price)
    # False when the asset does not trade on the current market date.
    is_trading: Mapped[bool] = mapped_column(Boolean)
    mode: Mapped[str] = mapped_column(String(10))
    source: Mapped[str] = mapped_column(String(40))
    quoted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class MarketClock(Base):
    """The date and time inside the simulation. There is only one row."""

    __tablename__ = "market_clock"
    __table_args__ = (
        CheckConstraint("id = 1", name="single_row"),
        CheckConstraint("status IN ('running', 'paused', 'finished')", name="status"),
    )

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, autoincrement=False)
    market_date: Mapped[date] = mapped_column(Date)
    step: Mapped[int] = mapped_column(SmallInteger)
    status: Mapped[str] = mapped_column(String(10))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class Fundamentals(Base):
    __tablename__ = "fundamentals"
    __table_args__ = (UniqueConstraint("asset_id", "period_end", "period_type"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"))
    period_end: Mapped[date] = mapped_column(Date)
    period_type: Mapped[str] = mapped_column(String(10))
    # When the figures may be used. Prevents reading results before publication.
    published_at: Mapped[date] = mapped_column(Date)
    revenue: Mapped[Decimal | None] = mapped_column(Amount)
    net_income: Mapped[Decimal | None] = mapped_column(Amount)
    total_assets: Mapped[Decimal | None] = mapped_column(Amount)
    total_debt: Mapped[Decimal | None] = mapped_column(Amount)
    equity: Mapped[Decimal | None] = mapped_column(Amount)
    shares: Mapped[Decimal | None] = mapped_column(Numeric(24, 0))
    eps: Mapped[Decimal | None] = mapped_column(Numeric(12, 4))
    source: Mapped[str] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class EconomicSeries(Base):
    __tablename__ = "economic_series"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    code: Mapped[str] = mapped_column(String(50), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    country: Mapped[str | None] = mapped_column(String(2))
    unit: Mapped[str] = mapped_column(String(30))
    # Days between the date of a value and its publication. Prevents reading
    # a figure before it was known.
    publication_days: Mapped[int] = mapped_column(SmallInteger)
    # Empty until the first import.
    source: Mapped[str | None] = mapped_column(String(40))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class EconomicObservation(Base):
    __tablename__ = "economic_observations"

    series_id: Mapped[int] = mapped_column(ForeignKey("economic_series.id"), primary_key=True)
    observed_on: Mapped[date] = mapped_column(Date, primary_key=True)
    value: Mapped[Decimal] = mapped_column(Numeric(20, 6))
