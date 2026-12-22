"""Bond valuation from a yield curve.

Simplification: the yield published for a maturity is used to discount every
payment of a bond with the same remaining life. Rates are compounded at the
coupon frequency, and prices are for 100 of face value.
"""

from dataclasses import dataclass
from datetime import date

import numpy as np

DAYS_PER_YEAR = 365.25


@dataclass(frozen=True)
class BondValue:
    clean_price: float
    accrued_interest: float
    modified_duration: float


def curve_yield(curve: dict[float, float], years: float) -> float:
    """Read a yield, in percent, between the known maturities (in years)."""
    maturities = sorted(curve)
    return float(np.interp(years, maturities, [curve[m] for m in maturities]))


def remaining_coupons(frequency: int, maturity: date, on: date) -> int:
    periods = (maturity - on).days / DAYS_PER_YEAR * frequency
    return max(0, int(np.ceil(periods - 1e-9)))


def accrued_interest(coupon_rate: float, frequency: int, maturity: date, on: date) -> float:
    """Interest earned since the last coupon, for 100 of face value."""
    periods = (maturity - on).days / DAYS_PER_YEAR * frequency
    if periods <= 0:
        return 0.0
    return 100 * coupon_rate / frequency * (remaining_coupons(frequency, maturity, on) - periods)


def value_bond(
    coupon_rate: float, frequency: int, maturity: date, on: date, yield_percent: float
) -> BondValue:
    """The clean price excludes interest earned since the last coupon."""
    years = (maturity - on).days / DAYS_PER_YEAR
    if years <= 0:
        return BondValue(100.0, 0.0, 0.0)
    periods = years * frequency
    count = remaining_coupons(frequency, maturity, on)
    # Time to each payment, in coupon periods. The first one may be partial.
    times = periods - count + 1 + np.arange(count)
    coupon = 100 * coupon_rate / frequency
    payments = np.full(count, coupon)
    payments[-1] += 100
    rate = yield_percent / 100 / frequency
    present = payments * (1 + rate) ** -times
    dirty_price = float(present.sum())
    accrued = accrued_interest(coupon_rate, frequency, maturity, on)
    macaulay = float((present * times).sum()) / dirty_price / frequency
    return BondValue(dirty_price - accrued, accrued, macaulay / (1 + rate))
