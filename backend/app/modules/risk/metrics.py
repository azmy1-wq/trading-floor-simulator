"""Risk formulas. Same conventions as Excel: STDEV.S and PERCENTILE.INC."""

import numpy as np
from numpy.typing import NDArray

Array = NDArray[np.float64]

TRADING_DAYS = 252
CONFIDENCE = 0.95


def daily_returns(prices: Array) -> Array:
    """One row per day, one column per asset."""
    result: Array = prices[1:] / prices[:-1] - 1
    return result


def historical_pnl(values: Array, returns: Array) -> Array:
    """What today's holdings would have won or lost on each past day."""
    result: Array = returns @ values
    return result


def value_at_risk(pnl: Array) -> float:
    """Loss that was exceeded on 5% of the days only. Never negative."""
    return max(0.0, -float(np.percentile(pnl, (1 - CONFIDENCE) * 100)))


def expected_shortfall(pnl: Array) -> float:
    """Average loss on those worst days."""
    threshold = np.percentile(pnl, (1 - CONFIDENCE) * 100)
    return max(0.0, -float(pnl[pnl <= threshold].mean()))


def annual_volatility(returns: Array) -> float:
    return float(np.std(returns, ddof=1) * np.sqrt(TRADING_DAYS))


def beta(returns: Array, benchmark: Array) -> float | None:
    variance = float(np.var(benchmark, ddof=1))
    if variance == 0:
        return None
    return float(np.cov(returns, benchmark, ddof=1)[0, 1]) / variance


def sharpe_ratio(returns: Array, risk_free_rate: float) -> float | None:
    volatility = annual_volatility(returns)
    if volatility < 1e-9:
        return None
    return (float(returns.mean()) * TRADING_DAYS - risk_free_rate) / volatility


def max_drawdown(values: Array) -> float:
    """Largest fall from an earlier peak, as a share of that peak."""
    peaks = np.maximum.accumulate(values)
    return float(np.max(1 - values / peaks))


def herfindahl(weights: Array) -> float:
    """Sum of squared weights: 1 for a single holding, 1/n for n equal holdings."""
    return float(np.sum(weights**2))


def correlation(returns: Array) -> Array:
    """An asset whose price never moved gives NaN."""
    with np.errstate(invalid="ignore", divide="ignore"):
        result: Array = np.atleast_2d(np.corrcoef(returns, rowvar=False))
    return result
