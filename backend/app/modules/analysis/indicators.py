"""Technical indicators, with their usual definitions.

Each function returns one value per day. The first days, before there is enough
history, are NaN. The value of a day never depends on later days.
"""

import numpy as np
from numpy.typing import NDArray

Array = NDArray[np.float64]


def _smooth(values: Array, period: int, weight: float) -> Array:
    """Exponential smoothing that starts from the simple mean of the first `period` values."""
    result = np.full(len(values), np.nan)
    known = np.flatnonzero(~np.isnan(values))
    if len(known) < period:
        return result
    start = known[0] + period - 1
    current = float(values[known[0] : start + 1].mean())
    result[start] = current
    for day in range(start + 1, len(values)):
        current += weight * (float(values[day]) - current)
        result[day] = current
    return result


def moving_average(close: Array, period: int) -> Array:
    result = np.full(len(close), np.nan)
    if len(close) >= period:
        result[period - 1 :] = np.lib.stride_tricks.sliding_window_view(close, period).mean(axis=1)
    return result


def exponential_average(values: Array, period: int) -> Array:
    return _smooth(values, period, 2 / (period + 1))


def rsi(close: Array, period: int = 14) -> Array:
    """Relative strength index of Wilder, from 0 to 100."""
    change = np.diff(close, prepend=np.nan)
    gain = _smooth(np.where(np.isnan(change), np.nan, np.maximum(change, 0)), period, 1 / period)
    loss = _smooth(np.where(np.isnan(change), np.nan, np.maximum(-change, 0)), period, 1 / period)
    total = gain + loss
    # A price that never moves is neither strong nor weak.
    share = np.divide(gain, total, out=np.full(len(close), 0.5), where=total > 0)
    return np.where(np.isnan(total), np.nan, 100 * share)


def macd(close: Array, fast: int = 12, slow: int = 26, signal: int = 9) -> tuple[Array, Array]:
    """The MACD line and its signal line."""
    line = exponential_average(close, fast) - exponential_average(close, slow)
    return line, exponential_average(line, signal)


def bollinger(close: Array, period: int = 20, width: float = 2.0) -> tuple[Array, Array]:
    """Lower and upper bands around the moving average."""
    deviation = np.full(len(close), np.nan)
    if len(close) >= period:
        windows = np.lib.stride_tricks.sliding_window_view(close, period)
        deviation[period - 1 :] = windows.std(axis=1)
    middle = moving_average(close, period)
    return middle - width * deviation, middle + width * deviation


def average_true_range(high: Array, low: Array, close: Array, period: int = 14) -> Array:
    """Usual size of a day's move, gaps between days included."""
    previous = np.concatenate([[np.nan], close[:-1]])
    moves = np.array([high - low, np.abs(high - previous), np.abs(low - previous)])
    return _smooth(moves.max(axis=0), period, 1 / period)
