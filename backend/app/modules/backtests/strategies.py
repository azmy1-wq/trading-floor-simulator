"""The four strategies. Each one says, at the close of a day, whether to hold the asset.

A decision only uses the closes up to that day. To add a strategy: describe its
settings in `schemas.py`, then add its rule here.
"""

import numpy as np
from numpy.typing import NDArray

from app.modules.analysis import indicators
from app.modules.backtests.schemas import (
    AverageCrossover,
    BuyAndHold,
    Momentum,
    RsiReversion,
    Strategy,
)

Array = NDArray[np.float64]
Decisions = NDArray[np.bool_]


def days_needed(strategy: Strategy) -> int:
    """Closes needed before the first decision."""
    match strategy:
        case BuyAndHold():
            return 1
        case AverageCrossover():
            return strategy.long
        case RsiReversion():
            return strategy.period + 1
        case Momentum():
            return strategy.lookback + 1


def decide(strategy: Strategy, close: Array, first: int) -> Decisions:
    """True on the days whose close says to hold. Days before `first` are ignored."""
    match strategy:
        case BuyAndHold():
            hold = np.ones(len(close), dtype=np.bool_)
        case AverageCrossover():
            hold = indicators.moving_average(close, strategy.short) > indicators.moving_average(
                close, strategy.long
            )
        case RsiReversion():
            hold = _between_levels(
                indicators.rsi(close, strategy.period),
                strategy.buy_below,
                strategy.sell_above,
                first,
            )
        case Momentum():
            hold = np.zeros(len(close), dtype=np.bool_)
            hold[strategy.lookback :] = close[strategy.lookback :] > close[: -strategy.lookback]
    hold[:first] = False
    return hold


def _between_levels(rsi: Array, buy_below: float, sell_above: float, first: int) -> Decisions:
    """Out of the market at first. Then each level crossed changes the decision."""
    hold = np.zeros(len(rsi), dtype=np.bool_)
    holding = False
    for day in range(first, len(rsi)):
        if rsi[day] < buy_below:
            holding = True
        elif rsi[day] > sell_above:
            holding = False
        hold[day] = holding
    return hold
