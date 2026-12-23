from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Identity,
    Numeric,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Card(Base):
    """A demonstration card. Its number is calculated when needed, never stored."""

    __tablename__ = "cards"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    is_frozen: Mapped[bool] = mapped_column(Boolean, server_default=text("false"))
    is_contactless: Mapped[bool] = mapped_column(Boolean, server_default=text("true"))
    monthly_limit: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CardEntry(Base):
    """The history of the card. The balance is the total of the amounts."""

    __tablename__ = "card_entries"
    __table_args__ = (CheckConstraint("kind IN ('reward', 'purchase')", name="kind"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("cards.user_id"), index=True)
    kind: Mapped[str] = mapped_column(String(10))
    label: Mapped[str] = mapped_column(String(100))
    # Negative for a purchase.
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
