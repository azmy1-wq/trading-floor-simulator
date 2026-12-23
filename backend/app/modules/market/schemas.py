"""Prices are sent as plain numbers: they are for display. The server uses its
own exact values for every calculation."""

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

AssetClass = Literal["stock", "bond", "commodity", "currency"]


class Record(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class ClockRead(BaseModel):
    market_time: datetime
    status: Literal["running", "paused", "finished"]


class QuoteRead(BaseModel):
    symbol: str
    name: str
    asset_class: AssetClass
    sector: str | None
    currency: str
    unit: str
    price: float
    previous_close: float | None
    change_percent: float | None
    day_open: float
    day_high: float
    day_low: float
    is_trading: bool
    source: str


class MarketRead(BaseModel):
    """`clock` is empty until the first import ends."""

    clock: ClockRead | None
    quotes: list[QuoteRead]


class BarRead(BaseModel):
    date: date
    open: float
    high: float
    low: float
    close: float
    volume: float | None


class TickRead(BaseModel):
    time: datetime
    price: float


class BookLevel(BaseModel):
    price: float
    quantity: float


class TradeRead(TickRead):
    quantity: float
    side: Literal["buy", "sell"]


class BookRead(BaseModel):
    """Calculated from the replayed price: past order books are not public."""

    # Best price first.
    bids: list[BookLevel]
    asks: list[BookLevel]
    spread: float
    # Latest first.
    trades: list[TradeRead]


class AccountsRead(Record):
    period_end: date
    published_at: date
    revenue: float | None
    net_income: float | None
    total_assets: float | None
    total_debt: float | None
    equity: float | None
    shares: float | None
    eps: float | None
    source: str


class BondRead(BaseModel):
    issuer: str
    face_value: float
    coupon_rate: float
    coupon_frequency: int
    maturity_date: date
    modified_duration: float | None


class AssetDetails(BaseModel):
    quote: QuoteRead
    bond: BondRead | None
    accounts: list[AccountsRead]


class ObservationRead(BaseModel):
    date: date
    value: float


class SeriesRead(BaseModel):
    code: str
    name: str
    unit: str
    source: str | None
    observations: list[ObservationRead]


class AssetStatus(BaseModel):
    id: int
    symbol: str
    name: str
    asset_class: AssetClass
    is_active: bool
    source: str | None
    days: int
    first_date: date | None
    last_date: date | None


class JobRead(Record):
    id: int
    job_type: str
    status: Literal["queued", "running", "done", "failed"]
    result: dict[str, Any] | None
    error: str | None
    created_at: datetime
    finished_at: datetime | None


class DataStatus(BaseModel):
    clock: ClockRead | None
    # What remains of the replay: whole market days, and running time of the application.
    days_left: int
    seconds_left: float
    worker_alive: bool
    assets: list[AssetStatus]
    jobs: list[JobRead]


class AssetUpdate(BaseModel):
    is_active: bool


class ReplayCommand(BaseModel):
    action: Literal["pause", "resume", "restart"]
