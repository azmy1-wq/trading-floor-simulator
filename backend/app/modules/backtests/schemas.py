import datetime as dt
from decimal import Decimal
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.market.schemas import AssetClass


class BuyAndHold(BaseModel):
    """Buy on the first day and keep."""

    type: Literal["buy_and_hold"] = "buy_and_hold"


class AverageCrossover(BaseModel):
    """Hold while the short moving average is above the long one."""

    type: Literal["average_crossover"] = "average_crossover"
    short: int = Field(default=20, ge=2, le=100)
    long: int = Field(default=50, ge=5, le=250)

    @model_validator(mode="after")
    def short_is_shorter(self) -> Self:
        if self.short >= self.long:
            raise ValueError("The short average must use fewer days than the long one.")
        return self


class RsiReversion(BaseModel):
    """Buy after a strong fall, sell after a strong rise."""

    type: Literal["rsi_reversion"] = "rsi_reversion"
    period: int = Field(default=14, ge=2, le=50)
    buy_below: int = Field(default=30, ge=5, le=50)
    sell_above: int = Field(default=70, ge=50, le=95)

    @model_validator(mode="after")
    def levels_are_apart(self) -> Self:
        if self.buy_below >= self.sell_above:
            raise ValueError("The buying level must be below the selling level.")
        return self


class Momentum(BaseModel):
    """Hold while the price is above its level of some days ago."""

    type: Literal["momentum"] = "momentum"
    lookback: int = Field(default=120, ge=5, le=250)


Strategy = Annotated[
    BuyAndHold | AverageCrossover | RsiReversion | Momentum, Field(discriminator="type")
]


class BacktestRequest(BaseModel):
    symbol: str
    start: dt.date
    end: dt.date
    initial_cash: Annotated[Decimal, Field(ge=100, le=1_000_000_000, decimal_places=2)]
    strategies: Annotated[list[Strategy], Field(min_length=1, max_length=4)]

    @model_validator(mode="after")
    def each_strategy_once(self) -> Self:
        if len({item.type for item in self.strategies}) < len(self.strategies):
            raise ValueError("Choose each strategy only once.")
        return self


class Costs(BaseModel):
    """Shares of the price or of the amount, as they were for this test."""

    commission: float
    half_spread: float
    slippage: float


class Trade(BaseModel):
    """`profit` is given for a sale, after all costs."""

    date: dt.date
    side: Literal["buy", "sell"]
    quantity: float
    price: float
    fees: float
    profit: float | None


class Metrics(BaseModel):
    """Rates are fractions. Empty: too few moves to calculate it."""

    final_value: float
    total_return: float
    annual_return: float
    volatility: float
    sharpe_ratio: float | None
    max_drawdown: float
    trades: int
    winning_sales: int
    sales: int
    fees: float
    time_invested: float


class Record(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ResultRead(Record):
    strategy: Strategy
    metrics: Metrics
    # One value for each date of the test.
    values: list[float]
    trades: list[Trade]


class BacktestSummary(Record):
    id: int
    symbol: str
    name: str
    asset_class: AssetClass
    start_date: dt.date
    end_date: dt.date
    created_at: dt.datetime
    strategies: list[str]


class BacktestRead(BacktestSummary):
    initial_cash: float
    costs: Costs
    risk_free_rate: float
    dates: list[dt.date]
    results: list[ResultRead]
