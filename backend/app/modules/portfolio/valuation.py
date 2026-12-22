"""What each asset is worth now, and what a portfolio is worth."""

from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.market.bonds import accrued_interest
from app.modules.market.models import Asset, LatestQuote
from app.modules.portfolio.models import Position

CENT = Decimal("0.01")


def money(value: Decimal) -> Decimal:
    return value.quantize(CENT, ROUND_HALF_UP)


@dataclass(frozen=True)
class AssetPrice:
    """A quote. For a bond, `price` leaves out the interest earned since the last coupon."""

    asset_id: int
    symbol: str
    asset_class: str
    price: Decimal
    accrued: Decimal
    is_trading: bool
    is_active: bool

    @property
    def full_price(self) -> Decimal:
        return self.price + self.accrued

    def value(self, quantity: Decimal) -> Decimal:
        return money(quantity * self.full_price)


def load_prices(session: Session, on: date) -> dict[int, AssetPrice]:
    """Current price of every asset, by asset id."""
    rows = session.execute(
        select(Asset, LatestQuote).join(LatestQuote, LatestQuote.asset_id == Asset.id)
    ).unique()
    prices = {}
    for asset, quote in rows:
        accrued = Decimal(0)
        if asset.bond is not None:
            accrued = Decimal(
                str(
                    accrued_interest(
                        float(asset.bond.coupon_rate),
                        asset.bond.coupon_frequency,
                        asset.bond.maturity_date,
                        on,
                    )
                )
            ).quantize(Decimal("0.000001"))
        prices[asset.id] = AssetPrice(
            asset_id=asset.id,
            symbol=asset.symbol,
            asset_class=asset.asset_class,
            price=quote.price,
            accrued=accrued,
            is_trading=quote.is_trading,
            is_active=asset.is_active,
        )
    return prices


def holdings_value(positions: Iterable[Position], prices: dict[int, AssetPrice]) -> Decimal:
    return sum((prices[p.asset_id].value(p.quantity) for p in positions), Decimal(0))
