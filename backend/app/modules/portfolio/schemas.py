"""Amounts are sent as plain numbers, for display. Calculations stay on the server."""

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.modules.market.schemas import AssetClass

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
TriggerPrice = Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=6)]


class PortfolioWrite(BaseModel):
    name: Name


class PortfolioCreate(PortfolioWrite):
    """Without an amount, the capital chosen in the profile applies."""

    initial_cash: Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=2)] | None = None


class Deposit(BaseModel):
    amount: Annotated[Decimal, Field(ge=1, max_digits=18, decimal_places=2)]


class PortfolioSummary(BaseModel):
    id: int
    name: str
    purpose: str
    total_value: float
    total_return: float


class PositionRead(BaseModel):
    id: int
    symbol: str
    name: str
    asset_class: AssetClass
    quantity: float
    average_cost: float | None
    price: float
    # Bonds only: interest since the last coupon. Part of the value, not of the price.
    accrued_interest: float
    value: float
    unrealised_pnl: float
    realised_pnl: float
    stop_loss: float | None
    take_profit: float | None
    opened_at: datetime
    closed_at: datetime | None


class PerformancePoint(BaseModel):
    """`benchmark` is the same starting money invested in the S&P 500 fund."""

    date: date
    value: float
    benchmark: float | None


class IntradayPoint(BaseModel):
    """Value inside the last market session, at each step of the replay."""

    time: datetime
    value: float


class PortfolioRead(BaseModel):
    id: int
    name: str
    purpose: str
    initial_cash: float
    cash: float
    total_value: float
    total_pnl: float
    total_return: float
    day_pnl: float
    realised_pnl: float
    unrealised_pnl: float
    open_positions: list[PositionRead]
    closed_positions: list[PositionRead]


class PositionProtection(BaseModel):
    """An empty value removes the protection."""

    stop_loss: TriggerPrice | None
    take_profit: TriggerPrice | None
