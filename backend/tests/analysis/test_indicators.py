"""`reference.json` was calculated with TA-Lib 0.8.4, on invented prices."""

import json
from pathlib import Path

import numpy as np
import pytest

from app.modules.analysis import indicators

REFERENCE = json.loads((Path(__file__).parent / "reference.json").read_text())
CLOSE, HIGH, LOW = (np.array(REFERENCE[name]) for name in ("close", "high", "low"))


def calculate(close: indicators.Array) -> dict[str, indicators.Array]:
    size = len(close)
    line, signal = indicators.macd(close)
    low, high = indicators.bollinger(close)
    return {
        "moving_average": indicators.moving_average(close, 20),
        "exponential_average": indicators.exponential_average(close, 20),
        "rsi": indicators.rsi(close),
        "macd": line,
        "macd_signal": signal,
        "band_low": low,
        "band_high": high,
        "true_range": indicators.average_true_range(HIGH[:size], LOW[:size], close),
    }


@pytest.mark.parametrize("name", REFERENCE["expected"])
def test_indicators_match_the_reference_library(name: str) -> None:
    values = calculate(CLOSE)[name]
    # TA-Lib starts the fast average of the MACD later. The difference fades out.
    after = 200 if name.startswith("macd") else 0
    for day, expected in zip(REFERENCE["days"], REFERENCE["expected"][name], strict=True):
        if day >= after:
            assert values[day] == pytest.approx(expected, abs=1e-6)


def test_later_prices_do_not_change_past_values() -> None:
    before = calculate(CLOSE)
    changed = CLOSE.copy()
    changed[300:] *= 3
    after = calculate(changed)
    for name, values in before.items():
        np.testing.assert_array_equal(values[:300], after[name][:300])


def test_short_or_flat_history() -> None:
    for values in calculate(CLOSE[:5]).values():
        assert np.isnan(values).all()
    assert indicators.rsi(np.full(30, 10.0))[-1] == 50
    assert indicators.rsi(np.arange(1.0, 31))[-1] == 100
