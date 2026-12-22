import numpy as np
import pytest

from app.modules.recommendations import optimizer
from app.modules.recommendations.optimizer import Bounds

NONE = np.zeros(2)


def bounds(
    count: int, highest: float = 1.0, class_limit: float = 1.0, invested: float = 1.0
) -> Bounds:
    return Bounds(np.full(count, highest), [np.arange(count)], class_limit, invested)


def test_the_least_risk_of_two_independent_assets() -> None:
    # Known result: weights in proportion to 1 / variance.
    risk = np.diag([0.0001, 0.0004])
    weights = optimizer.optimise(NONE, risk, 10, bounds(2))
    assert weights == pytest.approx([0.8, 0.2], abs=1e-4)


def test_a_good_prediction_attracts_money() -> None:
    risk = np.diag([0.0001, 0.0001])
    weights = optimizer.optimise(np.array([0.0002, 0.0]), risk, 10, bounds(2))
    # By hand: w1 - w2 = gain / (aversion x variance) = 0.2.
    assert weights == pytest.approx([0.6, 0.4], abs=1e-4)
    careful = optimizer.optimise(np.array([0.0002, 0.0]), risk, 20, bounds(2))
    assert careful[0] == pytest.approx(0.55, abs=1e-4)


def test_limits_are_respected() -> None:
    random = np.random.default_rng(3)
    returns = random.normal(0, 0.01, (250, 12)) * np.linspace(0.3, 2, 12)
    classes = [np.arange(8), np.arange(8, 12)]
    chosen = Bounds(np.full(12, 0.2), classes, 0.5, 0.9)
    gains = random.normal(0, 0.0005, 12)
    weights = optimizer.optimise(gains, optimizer.covariance(returns), 5, chosen)
    assert weights.min() >= 0 and weights.max() <= 0.2 + 1e-9
    assert all(weights[members].sum() <= 0.5 + 1e-6 for members in classes)
    # Weights under 1% stay in cash.
    assert 0.8 < weights.sum() <= 0.9 + 1e-6


def test_limits_too_tight_leave_cash() -> None:
    weights = optimizer.optimise(NONE, np.diag([0.0001, 0.0001]), 10, bounds(2, highest=0.1))
    assert weights == pytest.approx([0.1, 0.1])


def test_the_return_implied_by_a_probability() -> None:
    assert optimizer.expected_return(0.55, 0.55, 0.02) == 0
    # A rise in 84% of the cases: the average is one deviation above zero.
    assert optimizer.expected_return(0.8413, 0.5, 0.02) == pytest.approx(0.02, rel=1e-3)
    assert optimizer.expected_return(0.4, 0.5, 0.02) < 0
