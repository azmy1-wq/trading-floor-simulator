"""The simulated live market.

Stored days are played back one after the other. Each day is cut into steps
that start at the open, touch the high and the low, and end at the close. The
rest of the application only sees prices up to the clock, never the future.
"""

import random
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import distinct_on, insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.errors import ConflictError
from app.modules.market.models import Asset, LatestQuote, MarketClock, PriceBar
from app.modules.parameters.service import get_decimal

# The days of the simulation are the days on which this fund was traded.
CALENDAR_SYMBOL = "SPY"
STEPS = 24
OPENING, SESSION_MINUTES = time(9, 30), 390
CHANNEL = "market"


def get_clock(session: Session) -> MarketClock | None:
    return session.get(MarketClock, 1)


@dataclass(frozen=True)
class Moment:
    """One step of one market day."""

    day: date
    step: int

    @property
    def time(self) -> datetime:
        minutes = SESSION_MINUTES * self.step // (STEPS - 1)
        return datetime.combine(self.day, OPENING) + timedelta(minutes=minutes)


def market_time(clock: MarketClock) -> datetime:
    """Date and time in the simulation, in New York market hours."""
    return Moment(clock.market_date, clock.step).time


def day_path(key: str, bar: PriceBar) -> list[Decimal]:
    """Prices of one day. The same day always gives the same path."""
    generator = random.Random(f"{key}:{bar.bar_date}")  # noqa: S311  (not a secret)
    first, second = sorted(generator.sample(range(1, STEPS - 1), 2))
    extremes = [bar.high, bar.low]
    generator.shuffle(extremes)
    points = [(0, bar.open), (first, extremes[0]), (second, extremes[1]), (STEPS - 1, bar.close)]
    noise = (bar.high - bar.low) / 12
    path: list[Decimal] = []
    for (left, start), (right, end) in zip(points, points[1:], strict=False):
        for step in range(left, right):
            value = start + (end - start) * (step - left) / (right - left)
            if step != left:
                value += noise * Decimal(generator.uniform(-1, 1))
            path.append(min(bar.high, max(bar.low, value)).quantize(Decimal("0.000001")))
    return [*path, bar.close]


def last_session(session: Session, clock: MarketClock) -> list[Moment]:
    """The last full session up to now: the end of the day before, then today."""
    before = session.scalar(
        select(func.max(PriceBar.bar_date)).where(
            PriceBar.asset_id == _calendar(session), PriceBar.bar_date < clock.market_date
        )
    )
    today = [Moment(clock.market_date, step) for step in range(clock.step + 1)]
    if before is None:
        return today
    return [*(Moment(before, step) for step in range(clock.step, STEPS)), *today]


def session_prices(
    session: Session, assets: Sequence[Asset], moments: Sequence[Moment]
) -> dict[int, list[Decimal | None]]:
    """The prices that were shown at these moments. An untraded day repeats the last close."""
    days = {moment.day for moment in moments}
    ids = [asset.id for asset in assets]
    bars = {
        (bar.asset_id, bar.bar_date): bar
        for bar in session.scalars(
            select(PriceBar).where(PriceBar.asset_id.in_(ids), PriceBar.bar_date.in_(days))
        )
    }
    earlier = {day: _closes_before(session, day) for day in days}
    result: dict[int, list[Decimal | None]] = {}
    for asset in assets:
        paths = {
            day: day_path(asset.symbol, bars[asset.id, day])
            for day in days
            if (asset.id, day) in bars
        }
        prices: list[Decimal | None] = []
        for moment in moments:
            previous = earlier[moment.day].get(asset.id)
            if moment.day in paths:
                prices.append(paths[moment.day][moment.step])
            else:
                prices.append(previous.close if previous else None)
        result[asset.id] = prices
    return result


def _calendar(session: Session) -> int | None:
    return session.scalar(select(Asset.id).where(Asset.symbol == CALENDAR_SYMBOL))


def follow_new_data(session: Session) -> None:
    """After an import: start the first time, or carry on with the new days."""
    clock = session.get(MarketClock, 1, with_for_update=True, populate_existing=True)
    if clock is None:
        restart(session)
        return
    if clock.status == "finished" and _next_day(session, clock.market_date):
        clock.status = "running"
    publish(session)
    session.commit()


def _next_day(session: Session, day: date) -> date | None:
    return session.scalar(
        select(func.min(PriceBar.bar_date)).where(
            PriceBar.asset_id == _calendar(session), PriceBar.bar_date > day
        )
    )


def remaining(session: Session) -> tuple[int, float]:
    """Market days still to play after today, and the seconds they take with this one."""
    clock = get_clock(session)
    if clock is None:
        return 0, 0.0
    days = (
        session.scalar(
            select(func.count()).where(
                PriceBar.asset_id == _calendar(session), PriceBar.bar_date > clock.market_date
            )
        )
        or 0
    )
    steps = days * STEPS + STEPS - 1 - clock.step
    return days, steps * float(get_decimal(session, "market.step_seconds"))


def first_day(session: Session) -> date | None:
    """The first day of the replay window, where a restart begins."""
    window = int(get_decimal(session, "market.replay_days"))
    days = session.scalars(
        select(PriceBar.bar_date)
        .where(PriceBar.asset_id == _calendar(session))
        .order_by(PriceBar.bar_date.desc())
        .limit(window)
    ).all()
    return days[-1] if days else None


def restart(session: Session) -> MarketClock:
    """Go back to the first day of the replay window."""
    day = first_day(session)
    if day is None:
        raise ConflictError("Import market data first.")
    clock = session.get(MarketClock, 1, with_for_update=True, populate_existing=True)
    if clock is None:
        clock = MarketClock(id=1, market_date=day, step=0, status="running")
        session.add(clock)
    else:
        clock.market_date, clock.step, clock.status = day, 0, "running"
    session.flush()
    publish(session)
    session.commit()
    return clock


def set_paused(session: Session, paused: bool) -> MarketClock:
    clock = session.get(MarketClock, 1, with_for_update=True, populate_existing=True)
    if clock is None:
        raise ConflictError("Import market data first.")
    if clock.status == "finished":
        raise ConflictError("The replay is finished. Restart it.")
    clock.status = "paused" if paused else "running"
    session.execute(text("SELECT pg_notify(:channel, '')"), {"channel": CHANNEL})
    session.commit()
    return clock


def advance(session: Session) -> bool:
    """Play one step. False when the market is paused, finished or empty."""
    clock = session.get(MarketClock, 1, with_for_update=True, populate_existing=True)
    if clock is None or clock.status != "running":
        session.rollback()
        return False
    if clock.step < STEPS - 1:
        clock.step += 1
    else:
        following = _next_day(session, clock.market_date)
        if following is None and get_settings().replay_loop:
            following = first_day(session)
        if following is None:
            clock.status = "finished"
        else:
            clock.market_date, clock.step = following, 0
    publish(session)
    session.commit()
    return True


def _closes_before(session: Session, day: date) -> dict[int, PriceBar]:
    query = (
        select(PriceBar)
        .where(PriceBar.bar_date < day)
        .order_by(PriceBar.asset_id, PriceBar.bar_date.desc())
        .ext(distinct_on(PriceBar.asset_id))
    )
    return {bar.asset_id: bar for bar in session.scalars(query)}


def publish(session: Session) -> None:
    """Write the current quotes, and tell the API that they changed."""
    clock = get_clock(session)
    if clock is None:
        return
    today = {
        bar.asset_id: bar
        for bar in session.scalars(select(PriceBar).where(PriceBar.bar_date == clock.market_date))
    }
    before = _closes_before(session, clock.market_date)
    now = datetime.now(UTC)
    rows = []
    # Hidden assets too: portfolios may still hold them.
    for asset in session.scalars(select(Asset)).unique():
        bar, previous = today.get(asset.id), before.get(asset.id)
        if bar is not None:
            seen = day_path(asset.symbol, bar)[: clock.step + 1]
        elif previous is not None:
            seen = [previous.close]
        else:
            continue
        reference = bar or previous
        rows.append(
            {
                "asset_id": asset.id,
                "price": seen[-1],
                "previous_close": previous.close if previous else None,
                "day_open": seen[0],
                "day_high": max(seen),
                "day_low": min(seen),
                "is_trading": bar is not None,
                "mode": "replay",
                "source": reference.source if reference else "",
                "quoted_at": now,
            }
        )
    if rows:
        statement = insert(LatestQuote).values(rows)
        session.execute(
            statement.on_conflict_do_update(
                index_elements=["asset_id"],
                set_={name: statement.excluded[name] for name in rows[0] if name != "asset_id"},
            )
        )
    session.execute(text("SELECT pg_notify(:channel, '')"), {"channel": CHANNEL})
