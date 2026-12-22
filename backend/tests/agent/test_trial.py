from datetime import date, timedelta
from typing import Any

import numpy as np
import pytest

from app.modules.agent import trial
from app.modules.agent.policy import Limits
from app.modules.agent.schemas import Settings
from app.modules.agent.signals import Book, History
from app.modules.backtests.schemas import Costs

FREE = Costs(commission=0, half_spread=0, slippage=0)
LIMITS = Limits(position=1, asset_class=1)
DAYS = [date(2026, 1, 1) + timedelta(days=n) for n in range(12)]


def make_book(opens: list[float], chances: dict[int, float], lows: Any = None) -> Book:
    """One asset whose close is its opening, in a calm rising market."""
    prices = np.array(opens, dtype=np.float64)
    count = len(prices)
    history = History(
        symbol="AAA",
        asset_class="stock",
        days=DAYS[:count],
        open=prices,
        low=prices if lows is None else np.array(lows, dtype=np.float64),
        close=prices,
        distance=np.full(count, 0.1),
        rsi=np.full(count, 50.0),
    )
    return Book(
        version=None,  # type: ignore[arg-type]
        calendar=DAYS[:count],
        volatility=np.full(count, 0.1),
        market_distance=np.full(count, 0.1),
        assets={1: history},
        chances={(1, DAYS[n]): (chance, 0.5, None) for n, chance in chances.items()},
        unusual=set(),
    )


def play(book: Book, costs: Costs = FREE, **settings: float) -> Any:
    chosen = Settings(position_share=0.25, stop_loss=0.5, **settings)
    return trial.play(book, chosen, LIMITS, 1000, costs)[0]


def test_a_decision_is_carried_out_at_the_next_opening() -> None:
    # Strong at the close of day 0, weak at the close of day 2.
    run = play(make_book([100, 110, 121, 99, 50], {0: 0.6, 1: 0.6, 2: 0.4, 3: 0.4}))
    assert [(trade.date, trade.side, trade.price) for trade in run.trades] == [
        (DAYS[1], "buy", 110),
        (DAYS[3], "sell", 99),
    ]
    quantity = run.trades[0].quantity
    assert quantity == pytest.approx(250 / 110, abs=1e-4)
    # The fall of day 4 comes after the sale.
    assert run.values == pytest.approx(
        [1000, 1000 + quantity * 11, 1000 - quantity * 11, 1000 - quantity * 11]
    )


def test_costs_lower_the_result() -> None:
    book = make_book([100, 100, 100, 100], {0: 0.6, 1: 0.4, 2: 0.4})
    assert play(book).values[-1] == pytest.approx(1000)
    costly = play(book, Costs(commission=0.01, half_spread=0.005, slippage=0.005))
    # Paid twice on a quarter of the money: about 2% each time.
    assert costly.values[-1] == pytest.approx(1000 - 2 * 250 * 0.02, abs=0.3)
    assert sum(trade.fees for trade in costly.trades) > 0


def test_the_automatic_sale() -> None:
    chances = dict.fromkeys(range(5), 0.6)
    book = make_book([100, 100, 100, 100, 100], chances, lows=[100, 100, 85, 100, 100])
    run, _ = trial.play(book, Settings(position_share=0.25, stop_loss=0.1), LIMITS, 1000, FREE)
    assert [(trade.side, trade.price) for trade in run.trades] == [("buy", 100), ("sell", 90)]
    # A price that opens under the level is sold at the opening, not at the level.
    book = make_book([100, 100, 70, 70, 70], chances)
    run, _ = trial.play(book, Settings(position_share=0.25, stop_loss=0.1), LIMITS, 1000, FREE)
    assert run.trades[1].price == 70


def test_a_portfolio_that_never_sells() -> None:
    book = make_book([100, 100, 120, 150], {0: 0.6})
    run = trial.keep(book, [1], 1000, FREE)
    assert run.values == pytest.approx([1000, 1200, 1500])
    assert len(run.trades) == 1


def test_the_end_of_the_history_changes_nothing_before_it() -> None:
    chances = {n: 0.4 + (n % 3) / 10 for n in range(10)}
    prices = [100, 104, 99, 107, 103, 111, 90, 95, 120, 101]
    whole = play(make_book(prices, chances))
    short = play(make_book(prices[:6], {n: chance for n, chance in chances.items() if n < 6}))
    assert whole.values[:5] == short.values
