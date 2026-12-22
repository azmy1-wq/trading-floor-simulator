"""What a data provider returns, whatever its origin."""

from dataclasses import dataclass, field
from datetime import date, datetime

SIMULATED = "simulated"


@dataclass(frozen=True)
class Bar:
    day: date
    open: float
    high: float
    low: float
    close: float
    adjusted_close: float
    volume: float | None = None


@dataclass(frozen=True)
class Accounts:
    """Yearly figures of a company, in its currency."""

    period_end: date
    published_at: date
    revenue: float | None = None
    net_income: float | None = None
    total_assets: float | None = None
    total_debt: float | None = None
    equity: float | None = None
    shares: float | None = None
    eps: float | None = None


@dataclass(frozen=True)
class Article:
    url: str
    title: str
    summary: str | None
    source: str
    published_at: datetime
    symbols: set[str] = field(default_factory=set)
