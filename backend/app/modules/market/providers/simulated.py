"""Invented data, used only when no real data can be downloaded.

It keeps the application usable without network. Every value is stored with
the source "simulated", which the interface shows. The same symbol and dates
always give the same values.
"""

import hashlib
from datetime import date, timedelta

import numpy as np

from app.modules.market.providers.base import Accounts, Bar

# Starting price, yearly drift and yearly volatility.
PRICE_MODEL = {
    "SPY": (380.0, 0.09, 0.17),
    "GOLD": (1900.0, 0.08, 0.15),
    "SILVER": (26.0, 0.06, 0.28),
    "OIL": (55.0, 0.04, 0.35),
    "GAS": (2.7, 0.02, 0.60),
    "EURUSD": (1.22, 0.0, 0.08),
    "GBPUSD": (1.36, 0.0, 0.09),
    "AUDUSD": (0.77, 0.0, 0.10),
    "NZDUSD": (0.72, 0.0, 0.10),
}
DEFAULT_MODEL = (150.0, 0.10, 0.28)

# Long-term level, daily movement, and days between two observations.
SERIES_MODEL = {
    "DGS1": (3.6, 0.04, 1),
    "DGS2": (3.7, 0.04, 1),
    "DGS5": (3.9, 0.04, 1),
    "DGS10": (4.1, 0.04, 1),
    "DGS30": (4.4, 0.04, 1),
    "VIXCLS": (19.0, 0.9, 1),
    "FEDFUNDS": (3.6, 0.10, 30),
    "UNRATE": (4.2, 0.10, 30),
    "CPIAUCSL": (290.0, 0.6, 30),
    "GDPC1": (21500.0, 60.0, 91),
}


def _random(name: str) -> np.random.Generator:
    return np.random.default_rng(int.from_bytes(hashlib.sha256(name.encode()).digest()[:8]))


def weekdays(start: date, before: date) -> list[date]:
    days = (start + timedelta(days=n) for n in range((before - start).days))
    return [day for day in days if day.weekday() < 5]


def bars(symbol: str, start: date, before: date) -> list[Bar]:
    price, drift, volatility = PRICE_MODEL.get(symbol, DEFAULT_MODEL)
    random = _random(symbol)
    daily = volatility / np.sqrt(252)
    result = []
    for day in weekdays(start, before):
        opening = price * float(np.exp(random.normal(0, daily * 0.3)))
        close = opening * float(np.exp(random.normal(drift / 252, daily)))
        reach = np.abs(random.normal(0, daily * 0.5, 2))
        result.append(
            Bar(
                day=day,
                open=opening,
                high=max(opening, close) * float(1 + reach[0]),
                low=min(opening, close) * float(1 - min(reach[1], 0.5)),
                close=close,
                adjusted_close=close,
            )
        )
        price = close
    return result


def series(code: str, start: date, before: date) -> dict[date, float]:
    level, movement, spacing = SERIES_MODEL[code]
    random = _random(code)
    days = weekdays(start, before) if spacing == 1 else []
    if spacing > 1:
        days = [start + timedelta(days=n) for n in range(0, (before - start).days, spacing)]
    value, result = level, {}
    for day in days:
        value += 0.01 * (level - value) + float(random.normal(0, movement))
        value = max(value, level * 0.1)
        result[day] = round(value, 4)
    return result


def accounts(symbol: str, before: date) -> list[Accounts]:
    random = _random(f"{symbol}-accounts")
    revenue, shares = float(random.uniform(40e9, 300e9)), float(random.uniform(1e9, 8e9))
    result = []
    for year in range(before.year - 6, before.year):
        revenue *= 1 + float(random.normal(0.06, 0.04))
        net_income = revenue * float(random.uniform(0.10, 0.22))
        result.append(
            Accounts(
                period_end=date(year, 12, 31),
                published_at=date(year, 12, 31) + timedelta(days=90),
                revenue=revenue,
                net_income=net_income,
                total_assets=revenue * 1.6,
                total_debt=revenue * 0.35,
                equity=revenue * 0.7,
                shares=shares,
                eps=net_income / shares,
            )
        )
    return result
