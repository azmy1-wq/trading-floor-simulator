"""The one place where a prize becomes money.

`DemoPayout` writes promotional dollars on the demo card. To pay for real,
write another provider that calls the card issuer, and return it from
`get_provider`. Read "Before real money" in docs/technical-reference.md first.
"""

from decimal import Decimal
from typing import Protocol

from sqlalchemy.orm import Session

from app.modules.cards import service as cards


class PayoutProvider(Protocol):
    def pay(self, session: Session, user_id: int, amount: Decimal, claim_id: int) -> None:
        """Pay once for a claim. An error cancels the whole decision."""


class DemoPayout:
    def pay(self, session: Session, user_id: int, amount: Decimal, claim_id: int) -> None:
        cards.credit(session, user_id, amount, f"Learning prize, claim {claim_id}")


def get_provider() -> PayoutProvider:
    return DemoPayout()
