import numpy as np
import pytest

from app.modules.scenarios.game import judge, largest_fall, play
from app.modules.scenarios.schemas import Split, Week
from app.modules.scenarios.service import find_period

FALL = Week(shares=-0.1, bonds=0.02, gold=0)
RISE = Week(shares=0.2, bonds=0, gold=0)
HALF = Split(shares=0.5, bonds=0.5, gold=0)
NOTHING = Split(shares=0, bonds=0, gold=0)


def test_worked_example() -> None:
    values, costs = play([FALL, RISE], [HALF, HALF], 1000, 0)
    # 500 x 0.9 + 500 x 1.02 = 960, shared again: 480 x 1.2 + 480 = 1056.
    assert values == pytest.approx([1000, 960, 1056])
    assert costs == 0
    # Left alone: 450 x 1.2 + 510 = 1050.
    assert play([FALL, RISE], [HALF, None], 1000, 0)[0] == pytest.approx([1000, 960, 1050])


def test_costs_are_paid_on_what_changes() -> None:
    values, costs = play([FALL, RISE], [Split(shares=1, bonds=0, gold=0), NOTHING], 1000, 0.01)
    # 1000 bought, 990 left, 891 after the fall, then 891 sold.
    assert costs == pytest.approx(10 + 8.91)
    assert values == pytest.approx([1000, 891, 882.09])
    assert play([FALL], [NOTHING], 1000, 0.01) == ([1000, 1000], 0)


def test_judgement() -> None:
    assert largest_fall([100, 120, 90, 130]) == pytest.approx(0.25)
    crash = judge([FALL, FALL], [HALF, HALF], 1000, 0)
    assert crash.shares_only == pytest.approx(-0.19)
    assert crash.passed and crash.result > -0.095
    # Staying in cash is not a success when the shares rise.
    assert not judge([RISE, RISE], [NOTHING, NOTHING], 1000, 0).passed


def test_the_largest_moves_are_found() -> None:
    prices = np.full(200, 100.0)
    prices[60:100] = np.linspace(100, 70, 40)
    prices[100:] = 70
    prices[150:190] = np.linspace(70, 99, 40)
    prices[190:] = 99
    assert 58 <= find_period(prices, "fall") <= 61
    assert 148 <= find_period(prices, "rise") <= 151
