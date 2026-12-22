import datetime as dt
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.backtests.schemas import Costs, Metrics
from app.modules.predictions.schemas import ModelSummary, Step

Action = Literal["buy", "sell", "hold"]
Regime = Literal["rising", "falling", "nervous"]
StrategyName = Literal["follow", "rebound", "protect"]


class Settings(BaseModel):
    """Fractions: 0.1 is 10%."""

    model_config = ConfigDict(extra="forbid")

    # Distance from the usual share of rises that the prediction must reach.
    margin: Annotated[float, Field(ge=0, le=0.2)] = 0.02
    # Part of the portfolio put in each purchase.
    position_share: Annotated[float, Field(ge=0.01, le=0.25)] = 0.1
    max_invested: Annotated[float, Field(ge=0.1, le=0.95)] = 0.9
    # Fall since the purchase that triggers an automatic sale.
    stop_loss: Annotated[float, Field(ge=0.02, le=0.5)] = 0.08


class Check(BaseModel):
    """A condition of the strategy. `value` is compared with `level` when both exist."""

    name: Literal[
        "strong",
        "weak",
        "above_average",
        "oversold",
        "calm",
        "usual_day",
        "news",
        "patience",
        "open",
        "room",
    ]
    passed: bool
    value: float | None = None
    level: float | None = None


class MarketState(BaseModel):
    """The S&P 500 at its last close."""

    as_of: dt.date
    regime: Regime
    strategy: StrategyName
    volatility: float | None
    distance: float | None


class Judgement(BaseModel):
    """Results five market days after the decisions."""

    count: int
    average_return: float
    # Rises after a purchase, falls after a sale.
    right_share: float


class Record(BaseModel):
    buy: Judgement | None
    sell: Judgement | None
    # Average return of every asset reviewed on the same days, chosen or not.
    everything: float | None
    ratings: int
    average_rating: float | None


class AgentRead(BaseModel):
    id: int
    portfolio_id: int
    status: Literal["running", "stopped"]
    settings: Settings
    last_day: dt.date | None
    record: Record


class AgentPage(BaseModel):
    agent: AgentRead | None
    market: MarketState | None
    # None while the model is trained, or when it knows days that are still in the future.
    model: ModelSummary | None


class DecisionRead(BaseModel):
    id: int
    day: dt.date
    symbol: str
    name: str
    action: Action
    regime: Regime
    strategy: StrategyName
    probability: float
    usual: float
    # filled or rejected. None without an order.
    order_status: str | None
    result: float | None
    rating: int | None


class DecisionPage(BaseModel):
    total: int
    items: list[DecisionRead]


class OrderResult(BaseModel):
    status: str
    quantity: float
    price: float | None
    fees: float | None
    risk_decision: str | None
    risk_reasons: list[str]


class DecisionDetail(DecisionRead):
    checks: list[Check]
    order: OrderResult | None
    # Why the model gave this probability. Empty when the model was replaced.
    base_probability: float | None
    steps: list[Step]


class RatingWrite(BaseModel):
    rating: Annotated[int, Field(ge=1, le=5)] | None


class TestCurve(BaseModel):
    name: Literal["agent", "equal_parts", "market"]
    values: list[float]
    metrics: Metrics


class TestRead(BaseModel):
    __test__ = False

    dates: list[dt.date]
    initial_cash: float
    costs: Costs
    risk_free_rate: float
    curves: list[TestCurve]
    # Days spent in each state of the market.
    regimes: dict[Regime, int]
    assets: int
    model: ModelSummary
