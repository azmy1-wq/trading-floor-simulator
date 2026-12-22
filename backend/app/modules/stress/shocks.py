"""The seven shocks. Each one is a size, always in the bad direction, for each of three years."""

from dataclasses import dataclass
from typing import Literal, get_args

Factor = Literal[
    "interest_rate",
    "equity_market",
    "unemployment",
    "gdp",
    "default_rate",
    "asset_quality",
    "income",
]
FACTORS: tuple[Factor, ...] = get_args(Factor)
YEARS = 3

# Largest size accepted, in percentage points or in percent.
LIMITS: dict[Factor, float] = {
    "interest_rate": 15,
    "equity_market": 90,
    "unemployment": 20,
    "gdp": 20,
    "default_rate": 500,
    "asset_quality": 90,
    "income": 90,
}

# For each factor, its size in years 1, 2 and 3. A missing factor does not move.
Shocks = dict[Factor, list[float]]


@dataclass(frozen=True)
class Year:
    """The shocks of one year, as fractions."""

    # Above today's level.
    interest_rate: float = 0
    # Fall of share prices during the year.
    equity_market: float = 0
    # Above today's level.
    unemployment: float = 0
    # Growth lost during the year.
    gdp: float = 0
    # Additional defaults, as a share of a usual year's defaults.
    default_rate: float = 0
    # Fall in the value of guarantees, against today.
    asset_quality: float = 0
    # Fall in the income of the bank, against today.
    income: float = 0


def years(
    shocks: Shocks, active: tuple[bool, ...] = (True,) * len(FACTORS), scale: float = 1
) -> list[Year]:
    """Only the active factors move. `scale` makes the whole scenario weaker or stronger."""
    falls = ("equity_market", "asset_quality", "income")
    return [
        Year(
            **{
                factor: min(shocks[factor][index] * scale / 100, 1 if factor in falls else 100)
                for factor, on in zip(FACTORS, active, strict=True)
                if on and factor in shocks
            }
        )
        for index in range(YEARS)
    ]
