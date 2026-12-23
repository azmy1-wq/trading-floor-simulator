from decimal import Decimal

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError
from app.modules.market import replay, service
from app.modules.market.models import Asset, LatestQuote, PriceBar
from app.modules.parameters.models import SystemParameter
from tests.market.fake_sources import FakeSources


def stored_bars(session: Session, symbol: str) -> list[PriceBar]:
    query = select(PriceBar).join(Asset, Asset.id == PriceBar.asset_id)
    return list(
        session.scalars(query.where(Asset.symbol == symbol).order_by(PriceBar.bar_date)).all()
    )


def restart_with(session: Session, days: int) -> None:
    session.get_one(SystemParameter, "market.replay_days").value = str(days)
    replay.restart(session)


def test_a_day_goes_from_open_to_close_and_touches_its_extremes(
    session: Session, market: FakeSources
) -> None:
    for bar in stored_bars(session, "AAPL"):
        path = replay.day_path("AAPL", bar)
        assert len(path) == replay.STEPS
        assert (path[0], path[-1]) == (bar.open, bar.close)
        assert (max(path), min(path)) == (bar.high, bar.low)
        assert path == replay.day_path("AAPL", bar)


def test_nothing_after_the_clock_is_visible(session: Session, market: FakeSources) -> None:
    restart_with(session, 10)
    bars = stored_bars(session, "AAPL")
    for _ in range(replay.STEPS + 5):
        replay.advance(session)
        clock = replay.get_clock(session)
        assert clock is not None
        shown = service.read_bars(session, "AAPL", 365)
        assert [bar.date for bar in shown] == [
            bar.bar_date for bar in bars if bar.bar_date <= clock.market_date
        ]
        today = next(bar for bar in bars if bar.bar_date == clock.market_date)
        seen = replay.day_path("AAPL", today)[: clock.step + 1]
        assert shown[-1].close == float(seen[-1])
        assert shown[-1].high == float(max(seen))
        for series in service.read_economy(session, 365):
            assert all(item.date < clock.market_date for item in series.observations)
        accounts = service.read_details(session, "AAPL").accounts
        assert accounts
        assert all(item.published_at <= clock.market_date for item in accounts)


def test_past_days_equal_the_stored_prices(session: Session, market: FakeSources) -> None:
    restart_with(session, 10)
    shown = service.read_bars(session, "AAPL", 365)[:-1]
    stored = stored_bars(session, "AAPL")[: len(shown)]
    assert [(b.date, b.open, b.high, b.low, b.close) for b in shown] == [
        (b.bar_date, float(b.open), float(b.high), float(b.low), float(b.close)) for b in stored
    ]


def test_the_replay_ends_then_restarts(session: Session, market: FakeSources) -> None:
    restart_with(session, 5)
    steps = 0
    while replay.advance(session):
        steps += 1
    # The last call only marks the end.
    assert steps == 5 * replay.STEPS
    clock = replay.get_clock(session)
    assert clock is not None and clock.status == "finished"
    last = stored_bars(session, "AAPL")[-1]
    asset_id = session.scalar(select(Asset.id).where(Asset.symbol == "AAPL"))
    assert session.get_one(LatestQuote, asset_id).price == last.close
    with pytest.raises(ConflictError):
        replay.set_paused(session, False)
    assert replay.restart(session).status == "running"


def test_an_asset_without_a_price_today_keeps_its_last_close(
    session: Session, market: FakeSources
) -> None:
    restart_with(session, 10)
    clock = replay.get_clock(session)
    assert clock is not None
    bars = stored_bars(session, "GOLD")
    today = next(bar for bar in bars if bar.bar_date == clock.market_date)
    previous = bars[bars.index(today) - 1]
    session.delete(today)
    session.commit()
    replay.advance(session)
    quote = session.get_one(LatestQuote, previous.asset_id, populate_existing=True)
    assert (quote.is_trading, quote.price) == (False, previous.close)
    assert quote.price > Decimal(0)


def test_remaining_counts_down_to_zero(session: Session, market: FakeSources) -> None:
    restart_with(session, 10)
    session.get_one(SystemParameter, "market.step_seconds").value = "5"
    days, seconds = replay.remaining(session)
    assert days == 9
    assert seconds == ((days + 1) * replay.STEPS - 1) * 5
    replay.advance(session)
    assert replay.remaining(session) == (days, seconds - 5)
    for _ in range(int(seconds / 5) - 1):
        replay.advance(session)
    assert replay.remaining(session) == (0, 0)
