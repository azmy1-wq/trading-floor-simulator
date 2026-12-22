from datetime import date, timedelta

import numpy as np
import pytest

from app.modules.backtests.engine import Prices, measure, simulate
from app.modules.backtests.schemas import (
    AverageCrossover,
    BuyAndHold,
    Costs,
    Momentum,
    RsiReversion,
    Strategy,
)
from app.modules.backtests.strategies import days_needed, decide

FREE = Costs(commission=0, half_spread=0, slippage=0)
USUAL = Costs(commission=0.001, half_spread=0.0005, slippage=0.0005)
STRATEGIES: list[Strategy] = [
    BuyAndHold(),
    AverageCrossover(short=5, long=20),
    RsiReversion(period=5, buy_below=40, sell_above=60),
    Momentum(lookback=10),
]


def series(close: list[float], opens: list[float] | None = None) -> Prices:
    days = [date(2025, 1, 1) + timedelta(days=n) for n in range(len(close))]
    return Prices(days, np.array(opens or close, dtype=float), np.array(close, dtype=float))


def random_prices(size: int = 300) -> Prices:
    close = 100 * np.exp(np.cumsum(np.random.default_rng(3).normal(0, 0.02, size)))
    return series(close.tolist(), (close * 1.001).tolist())


def test_buy_and_hold_calculated_by_hand() -> None:
    prices = series([90, 105, 110, 120], [90, 100, 106, 111])
    run = simulate(BuyAndHold(), prices, 1, 10_000, USUAL)
    # Bought at the opening of the first day: 100 x 1.001 = 100.10, plus 0.1%.
    # 10,000 / 100.2001 = 99.8002 shares, rounded down.
    (trade,) = run.trades
    assert (trade.date, trade.quantity, trade.price) == (prices.dates[1], 99.8002, 100.1)
    assert trade.fees == 9.99
    assert run.values == pytest.approx([99.8002 * 105, 99.8002 * 110, 99.8002 * 120], abs=0.01)
    metrics = measure(run, 10_000, 0)
    assert metrics.total_return == pytest.approx(0.197604, abs=1e-5)
    assert (metrics.trades, metrics.sales, metrics.time_invested) == (1, 0, 1)
    # From the starting cash: 4.79%, 4.76% and 9.09%. No fall.
    assert metrics.max_drawdown == 0


def test_a_decision_is_carried_out_at_the_next_opening() -> None:
    # Above its level of the day before on day 2, below it on day 4.
    prices = series([10, 10, 12, 13, 11, 11], [10, 10, 10, 20, 13, 15])
    strategy = Momentum.model_construct(type="momentum", lookback=1)
    run = simulate(strategy, prices, 2, 1000, FREE)
    assert [(t.side, t.date, t.price) for t in run.trades] == [
        ("buy", prices.dates[3], 20),
        ("sell", prices.dates[5], 15),
    ]
    assert run.values == [1000, 650, 550, 750]
    assert run.trades[1].profit == -250
    metrics = measure(run, 1000, 0)
    assert metrics.max_drawdown == pytest.approx(0.45)
    assert (metrics.sales, metrics.winning_sales, metrics.time_invested) == (1, 0, 0.5)


def test_rules_of_the_strategies() -> None:
    rising = np.arange(1.0, 61)
    falling = rising[::-1].copy()
    assert decide(AverageCrossover(short=5, long=20), rising, 20).sum() == 40
    assert not decide(AverageCrossover(short=5, long=20), falling, 20).any()
    assert decide(Momentum(lookback=10), rising, 10)[10:].all()
    assert not decide(Momentum(lookback=10), falling, 10).any()
    # Bought after the fall, sold after the rise.
    hold = decide(RsiReversion(period=5), np.concatenate([falling, rising]), 6)
    assert hold[6:60].all() and not hold[-20:].any()


@pytest.mark.parametrize("strategy", STRATEGIES, ids=lambda s: s.type)
def test_future_prices_do_not_change_past_decisions(strategy: Strategy) -> None:
    prices = random_prices()
    changed = Prices(prices.dates, prices.open.copy(), prices.close.copy())
    changed.close[200:] *= 0.5
    changed.open[200:] *= 2
    first = days_needed(strategy)
    past = decide(strategy, prices.close, first)
    assert (past[:200] == decide(strategy, changed.close, first)[:200]).all()
    before = simulate(strategy, prices, 40, 1000, USUAL)
    after = simulate(strategy, changed, 40, 1000, USUAL)
    assert before.values[:160] == after.values[:160]


@pytest.mark.parametrize("strategy", STRATEGIES, ids=lambda s: s.type)
def test_costs_reduce_the_result(strategy: Strategy) -> None:
    prices = random_prices()
    free = simulate(strategy, prices, 40, 1000, FREE)
    paid = simulate(strategy, prices, 40, 1000, USUAL)
    assert free.trades and [t.date for t in free.trades] == [t.date for t in paid.trades]
    assert paid.values[-1] < free.values[-1]
