from datetime import datetime
from typing import Literal

from pydantic import BaseModel

Kind = Literal["opened", "trade", "refused", "coupon", "deposit"]


class Event(BaseModel):
    """Something that happened to one of the user's portfolios."""

    id: str
    kind: Kind
    portfolio_id: int
    portfolio: str
    symbol: str | None = None
    side: Literal["buy", "sell"] | None = None
    order_type: Literal["market", "limit", "stop_loss", "take_profit"] | None = None
    origin: Literal["user", "agent", "system"] | None = None
    quantity: float | None = None
    price: float | None = None
    amount: float | None = None
    realised_pnl: float | None = None
    reasons: list[str] = []
    market_time: datetime
    created_at: datetime
    is_new: bool


class Activity(BaseModel):
    unread: int
    events: list[Event]
