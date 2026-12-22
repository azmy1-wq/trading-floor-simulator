from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import BaseModel, Field, model_validator

from app.modules.portfolio.schemas import TriggerPrice

Side = Literal["buy", "sell"]


class OrderRequest(BaseModel):
    """There is no price: the server uses its own."""

    symbol: str
    side: Side
    order_type: Literal["market", "limit"] = "market"
    quantity: Annotated[Decimal, Field(gt=0, le=1_000_000_000, decimal_places=4)]
    limit_price: TriggerPrice | None = None

    @model_validator(mode="after")
    def limit_orders_have_a_price(self) -> Self:
        if (self.order_type == "limit") != (self.limit_price is not None):
            raise ValueError("A limit order needs a limit price, and a market order has none.")
        return self


class OrderCreate(OrderRequest):
    idempotency_key: UUID


class OrderPreview(BaseModel):
    """What the order would do now. `waiting`: the limit price is not reached yet."""

    waiting: bool
    price: float
    amount: float
    accrued_interest: float
    fees: float
    cash_after: float
    decision: Literal["accept", "warn", "reject"]
    reasons: list[str]
    position_share: float | None
    class_share: float | None
    var_share: float | None


class OrderRead(BaseModel):
    id: int
    symbol: str
    side: Side
    order_type: Literal["market", "limit", "stop_loss", "take_profit"]
    quantity: float
    trigger_price: float | None
    status: Literal["pending", "filled", "rejected", "cancelled"]
    origin: Literal["user", "agent", "system"]
    decision: Literal["accept", "warn", "reject"] | None
    reasons: list[str]
    market_time: datetime


class TransactionRead(BaseModel):
    id: int
    symbol: str
    side: Side
    order_type: Literal["market", "limit", "stop_loss", "take_profit"]
    quantity: float
    price: float
    amount: float
    accrued_interest: float
    fees: float
    realised_pnl: float | None
    market_time: datetime


class TransactionPage(BaseModel):
    total: int
    items: list[TransactionRead]
