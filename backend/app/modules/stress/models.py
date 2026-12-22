from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Numeric,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.modules.ml.models import ModelVersion

Amount = Numeric(20, 2)
Share = Numeric(10, 5)


class BankRecord(Base):
    __tablename__ = "banks"
    __table_args__ = (
        CheckConstraint("category IN ('conventional', 'non_conventional')", name="category"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(200), unique=True)
    category: Mapped[str] = mapped_column(String(20))
    country: Mapped[str] = mapped_column(String(2))
    # True for a bank that does not exist.
    is_synthetic: Mapped[bool] = mapped_column(Boolean)
    data_source: Mapped[str] = mapped_column(Text)


class BankFinancials(Base):
    """Accounts of one year, in millions of the currency. See `bank.Bank` for the meaning."""

    __tablename__ = "bank_financials"
    __table_args__ = (UniqueConstraint("bank_id", "fiscal_year"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    bank_id: Mapped[int] = mapped_column(ForeignKey("banks.id"))
    fiscal_year: Mapped[int] = mapped_column(SmallInteger)
    currency: Mapped[str] = mapped_column(String(3))
    total_assets: Mapped[Decimal] = mapped_column(Amount)
    gross_financing: Mapped[Decimal] = mapped_column(Amount)
    npl_ratio: Mapped[Decimal] = mapped_column(Share)
    provisions: Mapped[Decimal] = mapped_column(Amount)
    liquid_assets: Mapped[Decimal] = mapped_column(Amount)
    fixed_income: Mapped[Decimal] = mapped_column(Amount)
    equities: Mapped[Decimal] = mapped_column(Amount)
    duration: Mapped[Decimal] = mapped_column(Share)
    deposits: Mapped[Decimal] = mapped_column(Amount)
    equity: Mapped[Decimal] = mapped_column(Amount)
    tier1_capital: Mapped[Decimal] = mapped_column(Amount)
    total_capital: Mapped[Decimal] = mapped_column(Amount)
    risk_weighted_assets: Mapped[Decimal] = mapped_column(Amount)
    operating_income: Mapped[Decimal] = mapped_column(Amount)
    operating_costs: Mapped[Decimal] = mapped_column(Amount)
    cost_of_risk: Mapped[Decimal] = mapped_column(Amount)
    net_income: Mapped[Decimal] = mapped_column(Amount)
    floating_share: Mapped[Decimal] = mapped_column(Share)
    deposit_sensitivity: Mapped[Decimal] = mapped_column(Share)
    investment_accounts: Mapped[Decimal] = mapped_column(Amount)
    distributed_profit: Mapped[Decimal] = mapped_column(Amount)
    profit_reserve: Mapped[Decimal] = mapped_column(Amount)
    risk_reserve: Mapped[Decimal] = mapped_column(Amount)
    # Share of each kind of contract in the financing, for a non-conventional bank.
    financing_mix: Mapped[dict[str, float]] = mapped_column(JSONB)
    # Names of the figures that were estimated, because the bank does not publish them.
    estimated: Mapped[list[str]] = mapped_column(JSONB)
    bank: Mapped[BankRecord] = relationship(lazy="joined")


class StressScenario(Base):
    """A story of three bad years. Without an owner, it belongs to everyone."""

    __tablename__ = "stress_scenarios"
    __table_args__ = (
        CheckConstraint("origin IN ('predefined', 'user', 'generated')", name="origin"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(100))
    description: Mapped[str] = mapped_column(Text)
    origin: Mapped[str] = mapped_column(String(15))
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"), index=True)
    # Size of each shock in years 1, 2 and 3.
    shocks: Mapped[dict[str, list[float]]] = mapped_column(JSONB)


class StressTest(Base):
    """Several banks under several scenarios, with the same model and assumptions."""

    __tablename__ = "stress_tests"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    model_version_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id"))
    # As they were for this test: a later change does not alter it.
    assumptions: Mapped[dict[str, float]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    model_version: Mapped[ModelVersion] = relationship(lazy="joined")
    runs: Mapped[list["StressRun"]] = relationship(
        order_by="StressRun.id", cascade="all, delete-orphan", passive_deletes=True
    )


class StressRun(Base):
    """One bank under one scenario."""

    __tablename__ = "stress_runs"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    stress_test_id: Mapped[int] = mapped_column(
        ForeignKey("stress_tests.id", ondelete="CASCADE"), index=True
    )
    bank_financial_id: Mapped[int] = mapped_column(ForeignKey("bank_financials.id"))
    # Copy of the scenario, which may change or disappear later.
    scenario_name: Mapped[str] = mapped_column(String(100))
    shocks: Mapped[dict[str, list[float]]] = mapped_column(JSONB)
    resilience_level: Mapped[str] = mapped_column(String(15))
    # Indicators of today and of the three years, without and with the shocks.
    baseline: Mapped[list[dict[str, float]]] = mapped_column(JSONB)
    stressed: Mapped[list[dict[str, float]]] = mapped_column(JSONB)
    losses: Mapped[dict[str, float]] = mapped_column(JSONB)
    # Multiple of the scenario that brings the bank below the minimum.
    breaking_point: Mapped[float | None]
    financials: Mapped[BankFinancials] = relationship(lazy="joined")
