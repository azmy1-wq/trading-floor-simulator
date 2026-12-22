from datetime import date

import pytest

from app.modules.market.bonds import curve_yield, value_bond


def test_bond_is_worth_its_face_value_when_the_yield_equals_the_coupon() -> None:
    value = value_bond(0.04, 2, date(2036, 1, 1), date(2026, 1, 1), 4.0)
    assert value.clean_price == pytest.approx(100, abs=0.01)
    # Textbook value for a 10-year bond paying 4% twice a year.
    assert value.modified_duration == pytest.approx(8.176, abs=0.01)


def test_price_falls_when_yields_rise() -> None:
    on, end = date(2026, 1, 1), date(2036, 1, 1)
    base, up = (value_bond(0.04, 2, end, on, y) for y in (4.0, 4.01))
    # The duration predicts the change caused by 0.01 point.
    predicted = -base.modified_duration * 0.0001 * base.clean_price
    assert up.clean_price - base.clean_price == pytest.approx(predicted, rel=0.01)


def test_clean_price_has_no_jump_at_coupon_dates() -> None:
    end = date(2036, 7, 1)
    before, after = (
        value_bond(0.06, 2, end, day, 4.0) for day in (date(2026, 6, 30), date(2026, 7, 3))
    )
    assert before.accrued_interest > 2.9
    assert after.accrued_interest < 0.1
    assert after.clean_price == pytest.approx(before.clean_price, abs=0.05)


def test_curve_is_read_between_known_maturities() -> None:
    curve = {1.0: 3.0, 5.0: 4.0, 10.0: 4.5}
    assert curve_yield(curve, 3) == pytest.approx(3.5)
    assert curve_yield(curve, 0.2) == 3.0
    assert curve_yield(curve, 40) == 4.5
