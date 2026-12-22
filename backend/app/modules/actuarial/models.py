from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    ForeignKey,
    Identity,
    Integer,
    Numeric,
    SmallInteger,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, deferred, mapped_column, relationship

from app.core.database import Base

Amount = Numeric(18, 2)
Share = Numeric(6, 5)


class RiskData(Base):
    """Past contracts and claims, grouped by class. See `risk_data.Cells`."""

    __tablename__ = "actuarial_data"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    description: Mapped[str] = mapped_column(String(300))
    contracts: Mapped[int] = mapped_column(Integer)
    claims: Mapped[int] = mapped_column(Integer)
    # True when the contracts were invented.
    is_synthetic: Mapped[bool] = mapped_column(Boolean)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    cells: Mapped[dict[str, Any]] = deferred(mapped_column(JSONB))
    # Amount of each claim of the training part.
    claim_amounts: Mapped[list[float]] = deferred(mapped_column(JSONB))


class ActuarialModel(Base):
    """A pricing model trained by a user on the variables of their choice."""

    __tablename__ = "actuarial_models"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    data_id: Mapped[int] = mapped_column(ForeignKey("actuarial_data.id"))
    name: Mapped[str] = mapped_column(String(100))
    # The base and the factors, see `pricing.Tariff`.
    tariff: Mapped[dict[str, Any]] = mapped_column(JSONB)
    metrics: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    data: Mapped[RiskData] = relationship(lazy="joined")


class InsuranceProduct(Base):
    """A motor insurance contract. Rates are fractions, see `pricing.Terms`."""

    __tablename__ = "insurance_products"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    model_id: Mapped[int] = mapped_column(ForeignKey("actuarial_models.id"))
    name: Mapped[str] = mapped_column(String(100))
    months: Mapped[int] = mapped_column(SmallInteger)
    deductible: Mapped[Decimal] = mapped_column(Amount)
    coverage_limit: Mapped[Decimal | None] = mapped_column(Amount)
    safety: Mapped[Decimal] = mapped_column(Share)
    expenses: Mapped[Decimal] = mapped_column(Share)
    profit: Mapped[Decimal] = mapped_column(Share)
    model: Mapped[ActuarialModel] = relationship(lazy="joined")


class InsuranceQuote(Base):
    """The price of a product for an invented driver. It never changes."""

    __tablename__ = "insurance_quotes"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    product_id: Mapped[int] = mapped_column(
        ForeignKey("insurance_products.id", ondelete="CASCADE"), index=True
    )
    profile: Mapped[dict[str, Any]] = mapped_column(JSONB)
    # The terms of the product at that moment.
    terms: Mapped[dict[str, Any]] = mapped_column(JSONB)
    premium: Mapped[Decimal] = mapped_column(Amount)
    # Details of the price and factors of the profile.
    details: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    product: Mapped[InsuranceProduct] = relationship(lazy="joined")


class ClaimsTriangle(Base):
    """Total payments by year of accident and years of delay."""

    __tablename__ = "claims_triangles"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    # Without an owner, it belongs to everyone.
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    name: Mapped[str] = mapped_column(String(100))
    source: Mapped[str] = mapped_column(String(300))
    first_year: Mapped[int] = mapped_column(SmallInteger)
    amounts: Mapped[list[list[float]]] = mapped_column(JSONB)
