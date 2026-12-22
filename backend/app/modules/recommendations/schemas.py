import datetime as dt
from typing import Literal

from pydantic import BaseModel

Profile = Literal["cautious", "balanced", "bold"]


class RecommendationRequest(BaseModel):
    profile: Profile = "balanced"


class Line(BaseModel):
    """Weights are shares of the portfolio."""

    asset_id: int
    symbol: str
    name: str
    asset_class: str
    current: float
    target: float
    # Money to buy (positive) or sell (negative). Zero when the change is too small.
    trade: float
    volatility: float
    # Empty for an asset without a prediction, such as a bond.
    probability: float | None
    usual: float | None


class Measures(BaseModel):
    cash: float
    volatility: float
    value_at_risk: float
    # Number of equal holdings that would be as spread out.
    equivalent_holdings: float | None


class Comparison(BaseModel):
    before: Measures
    after: Measures
    fees: float


class OrderOutcome(BaseModel):
    symbol: str
    side: Literal["buy", "sell"]
    status: Literal["filled", "rejected", "closed"]
    quantity: float
    reasons: list[str]


class RecommendationRead(BaseModel):
    id: int
    portfolio_id: int
    profile: Profile
    market_day: dt.date
    created_at: dt.datetime
    total_value: float
    uses_model: bool
    status: Literal["proposed", "accepted", "dismissed"]
    # Prices of another day: the proposal must be calculated again.
    is_outdated: bool
    lines: list[Line]
    measures: Comparison
    results: list[OrderOutcome]
