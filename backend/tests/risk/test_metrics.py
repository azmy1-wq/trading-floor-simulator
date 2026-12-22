"""Expected values were calculated by hand or with the formula of a spreadsheet."""

import statistics

import numpy as np
import pytest

from app.modules.risk import metrics


def test_value_at_risk_and_expected_shortfall() -> None:
    # Results -100, -99, ... 0. PERCENTILE.INC(.; 5%) gives -95.
    pnl = np.arange(-100.0, 1.0)
    assert metrics.value_at_risk(pnl) == pytest.approx(95)
    # Mean of the six worst days: 100, 99, 98, 97, 96, 95.
    assert metrics.expected_shortfall(pnl) == pytest.approx(97.5)
    assert metrics.value_at_risk(np.array([1.0, 2.0, 3.0])) == 0


def test_volatility_uses_the_sample_deviation() -> None:
    returns = [0.01, -0.02, 0.015, 0.0, -0.005]
    expected = statistics.stdev(returns) * 252**0.5
    assert metrics.annual_volatility(np.array(returns)) == pytest.approx(expected)


def test_beta_and_sharpe() -> None:
    market = np.array([0.01, -0.02, 0.015, 0.0, -0.005])
    assert metrics.beta(market * 1.5, market) == pytest.approx(1.5)
    assert metrics.beta(market, np.zeros(5)) is None
    returns = np.array([0.001, 0.002, 0.003])
    # Mean 0.002 a day: 50.4% a year. Deviation 0.001 a day.
    assert metrics.sharpe_ratio(returns, 0.04) == pytest.approx((0.504 - 0.04) / 0.001 / 252**0.5)
    assert metrics.sharpe_ratio(np.zeros(5), 0.04) is None


def test_drawdown_and_concentration() -> None:
    assert metrics.max_drawdown(np.array([100.0, 120, 90, 130, 117])) == pytest.approx(0.25)
    assert metrics.max_drawdown(np.array([100.0, 101])) == 0
    assert metrics.herfindahl(np.array([0.5, 0.3, 0.2])) == pytest.approx(0.38)


def test_portfolio_pnl_combines_the_holdings() -> None:
    prices = np.array([[100.0, 50], [110, 45]])
    returns = metrics.daily_returns(prices)
    assert metrics.historical_pnl(np.array([1000.0, 2000]), returns) == pytest.approx([-100])
