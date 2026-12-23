"""A simulated order book.

Real past order books are not public. This one is centred on the replayed
price, with the same half spread as the orders of the simulator. Quantities
are drawn from the usual volume of the asset, and the same moment always gives
the same book.
"""

import random
from datetime import timedelta

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.market import replay
from app.modules.market.models import PriceBar
from app.modules.market.schemas import BookLevel, BookRead, TradeRead
from app.modules.market.service import get_active, read_intraday
from app.modules.parameters.service import get_decimal

LEVELS = 10
TRADES = 20
# Used for assets without a known volume, such as bonds and currencies.
USUAL_VOLUME = 1_000_000.0


def read_book(session: Session, symbol: str) -> BookRead:
    asset, quote, clock = get_active(session, symbol)
    usual = session.scalar(
        select(func.avg(PriceBar.volume)).where(
            PriceBar.asset_id == asset.id,
            PriceBar.bar_date < clock.market_date,
            PriceBar.bar_date >= clock.market_date - timedelta(days=30),
        )
    )
    volume = float(usual or USUAL_VOLUME)
    price = float(quote.price)
    half = price * float(get_decimal(session, "trading.half_spread_rate"))
    generator = random.Random(f"{asset.symbol}:{replay.market_time(clock)}")  # noqa: S311
    digits = 4 if price < 10 else 2
    # Levels are one tick apart at least, or the rounded prices would repeat.
    gap = max(half / 2, 10**-digits)

    def size(scale: float) -> float:
        return float(max(1, round(volume / scale * generator.uniform(0.3, 1.7))))

    def side(direction: int) -> list[BookLevel]:
        first = max(half, 10**-digits / 2)
        return [
            BookLevel(
                price=round(price + direction * (first + gap * level), digits),
                # Deeper levels usually hold more.
                quantity=size(20_000 / (1 + level / 4)),
            )
            for level in range(LEVELS)
        ]

    ticks = read_intraday(session, symbol)[-(TRADES + 1) :]
    trades = [
        TradeRead(
            time=tick.time,
            price=tick.price,
            quantity=float(
                max(
                    1,
                    round(
                        volume / 5_000 * random.Random(f"{symbol}:{tick.time}").uniform(0.2, 1.8)  # noqa: S311
                    ),
                )
            ),
            side="buy" if tick.price >= before.price else "sell",
        )
        for before, tick in zip(ticks, ticks[1:], strict=False)
    ]
    bids, asks = side(-1), side(1)
    return BookRead(
        bids=bids,
        asks=asks,
        spread=round(asks[0].price - bids[0].price, digits),
        trades=trades[::-1],
    )
