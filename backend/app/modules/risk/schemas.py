from pydantic import BaseModel


class Exposure(BaseModel):
    """`limit` is empty when no limit applies."""

    name: str
    value: float
    share: float
    limit: float | None


class CorrelationMatrix(BaseModel):
    symbols: list[str]
    values: list[list[float | None]]


class RiskRead(BaseModel):
    """Shares are fractions of the portfolio value. Empty: not enough history."""

    history_days: int
    value_at_risk: float | None
    value_at_risk_share: float | None
    value_at_risk_limit: float
    expected_shortfall: float | None
    volatility: float | None
    beta: float | None
    bond_duration: float | None
    sharpe_ratio: float | None
    max_drawdown: float | None
    performance_days: int
    herfindahl: float | None
    equivalent_holdings: float | None
    by_asset: list[Exposure]
    by_class: list[Exposure]
    by_currency: list[Exposure]
    correlation: CorrelationMatrix | None
