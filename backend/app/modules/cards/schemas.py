from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Merchant = Literal["Coffee shop", "Bookshop", "Online course", "Train ticket"]


class EntryRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    kind: Literal["reward", "purchase"]
    label: str
    amount: float
    created_at: datetime


class CardRead(BaseModel):
    holder: str
    last_digits: str
    # "MM/YY"
    expires: str
    # Name of the learning level.
    tier: str
    level: int
    is_frozen: bool
    is_contactless: bool
    monthly_limit: float
    spent_this_month: float
    # Promotional demo dollars, not money.
    balance: float
    merchants: list[Merchant]
    entries: list[EntryRead]


class CardSecrets(BaseModel):
    number: str
    security_code: str


class CardUpdate(BaseModel):
    """What is left out stays the same."""

    is_frozen: bool | None = None
    is_contactless: bool | None = None
    monthly_limit: Annotated[Decimal, Field(ge=10, le=5000, decimal_places=2)] | None = None


class Purchase(BaseModel):
    merchant: Merchant
    amount: Annotated[Decimal, Field(gt=0, le=5000, decimal_places=2)]
