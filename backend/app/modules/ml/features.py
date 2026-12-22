"""Turns stored prices into the variables that the models read.

The variables of a day only use what was known at its close. They have no unit
(percentages, ratios), so that one model learns from all the assets together.
"""

from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
from numpy.typing import NDArray
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.analysis import indicators
from app.modules.market import replay
from app.modules.market.models import Asset, EconomicObservation, EconomicSeries, PriceBar
from app.modules.market.providers.base import SIMULATED

Array = NDArray[np.float64]
Days = NDArray[np.datetime64]

# Days ahead of a prediction.
HORIZON = 5
# Days of history before the first anomaly check.
USUAL = 60

TREND_FEATURES = [
    "return_1",
    "return_5",
    "return_20",
    "return_60",
    "volatility",
    "volatility_change",
    "distance_50",
    "distance_200",
    "rsi",
    "macd_gap",
    "band_position",
    "market_return_5",
    "market_return_20",
    "rate_change",
    "fear_index",
]
ANOMALY_FEATURES = ["move", "volume", "range"]


@dataclass
class History:
    """Daily prices of one asset. `close` counts dividends."""

    days: Days
    high: Array
    low: Array
    raw_close: Array
    close: Array
    volume: Array


@dataclass
class Series:
    """An economic series, dated by the day its values were published."""

    days: Days
    values: Array


@dataclass
class MarketData:
    assets: dict[int, History]
    reference: History
    rate: Series
    fear: Series
    is_synthetic: bool


@dataclass
class Samples:
    """One line per asset and day, in order of day."""

    assets: NDArray[np.int64]
    days: Days
    values: Array

    def select(self, mask: NDArray[np.bool_]) -> "Samples":
        return Samples(self.assets[mask], self.days[mask], self.values[mask])


@dataclass
class TrendSamples(Samples):
    # Last day of the predicted period, and the return over it. Empty at the end of the history.
    target_days: Days
    target_returns: Array

    def select(self, mask: NDArray[np.bool_]) -> "TrendSamples":
        return TrendSamples(
            self.assets[mask],
            self.days[mask],
            self.values[mask],
            self.target_days[mask],
            self.target_returns[mask],
        )


def _load_series(session: Session, code: str) -> Series:
    rows = session.execute(
        select(
            EconomicObservation.observed_on,
            EconomicObservation.value,
            EconomicSeries.publication_days,
        )
        .join(EconomicSeries, EconomicSeries.id == EconomicObservation.series_id)
        .where(EconomicSeries.code == code)
        .order_by(EconomicObservation.observed_on)
    ).all()
    return Series(
        np.array([day + timedelta(days=delay) for day, _, delay in rows], dtype="datetime64[D]"),
        np.array([float(value) for _, value, _ in rows]),
    )


def load_market(session: Session) -> MarketData:
    """All stored prices, except bonds: theirs are calculated from interest rates."""
    rows = session.execute(
        select(
            PriceBar.asset_id,
            PriceBar.bar_date,
            PriceBar.high,
            PriceBar.low,
            PriceBar.close,
            PriceBar.adjusted_close,
            PriceBar.volume,
            PriceBar.source,
        )
        .join(Asset, Asset.id == PriceBar.asset_id)
        .where(Asset.asset_class != "bond")
        .order_by(PriceBar.asset_id, PriceBar.bar_date)
    ).all()
    grouped: dict[int, list[tuple[date, float, float, float, float, float]]] = {}
    for asset, day, high, low, close, adjusted, volume, _ in rows:
        grouped.setdefault(asset, []).append(
            (day, float(high), float(low), float(close), float(adjusted), float(volume or 0))
        )
    assets = {}
    for asset, bars in grouped.items():
        days, *columns = zip(*bars, strict=True)
        assets[asset] = History(
            np.array(days, dtype="datetime64[D]"), *(np.array(column) for column in columns)
        )
    reference = session.scalar(select(Asset.id).where(Asset.symbol == replay.CALENDAR_SYMBOL))
    if reference not in assets:
        raise ValueError("Import market data first.")
    return MarketData(
        assets=assets,
        reference=assets[reference],
        rate=_load_series(session, "DGS10"),
        fear=_load_series(session, "VIXCLS"),
        is_synthetic=any(row.source == SIMULATED for row in rows),
    )


def _change(values: Array, days: int) -> Array:
    """Relative change over a number of days."""
    result = np.full(len(values), np.nan)
    result[days:] = values[days:] / values[:-days] - 1
    return result


def _deviation(values: Array, period: int) -> Array:
    result = np.full(len(values), np.nan)
    if len(values) >= period:
        windows = np.lib.stride_tricks.sliding_window_view(values, period)
        result[period - 1 :] = windows.std(axis=1)
    return result


def _known(days: Days, source_days: Days, values: Array) -> Array:
    """The last value known on each day."""
    position = np.searchsorted(source_days, days, side="right") - 1
    if len(values) == 0:
        return np.full(len(days), np.nan)
    return np.where(position >= 0, values[np.maximum(position, 0)], np.nan)


def _trend_columns(item: History, market: MarketData) -> Array:
    close, reference, rate = item.close, market.reference, market.rate
    daily = _change(close, 1)
    volatility = _deviation(daily, 20) * np.sqrt(252)
    longer = _deviation(daily, 60) * np.sqrt(252)
    line, signal = indicators.macd(close)
    low, high = indicators.bollinger(close)
    width = high - low
    rate_change = np.full(len(rate.values), np.nan)
    rate_change[20:] = rate.values[20:] - rate.values[:-20]
    columns = {
        "return_1": daily,
        "return_5": _change(close, 5),
        "return_20": _change(close, 20),
        "return_60": _change(close, 60),
        "volatility": volatility,
        "volatility_change": np.divide(
            volatility, longer, out=np.ones(len(close)), where=longer > 0
        ),
        "distance_50": close / indicators.moving_average(close, 50) - 1,
        "distance_200": close / indicators.moving_average(close, 200) - 1,
        "rsi": indicators.rsi(close),
        "macd_gap": (line - signal) / close,
        "band_position": np.divide(
            close - low, width, out=np.full(len(close), 0.5), where=width > 0
        ),
        "market_return_5": _known(item.days, reference.days, _change(reference.close, 5)),
        "market_return_20": _known(item.days, reference.days, _change(reference.close, 20)),
        "rate_change": _known(item.days, rate.days, rate_change),
        "fear_index": _known(item.days, market.fear.days, market.fear.values),
    }
    return np.column_stack([columns[name] for name in TREND_FEATURES])


def trend_samples(market: MarketData) -> TrendSamples:
    parts = []
    for asset, item in market.assets.items():
        count = len(item.days)
        future = np.full(count, np.nan)
        ends = np.full(count, np.datetime64("NaT", "D"), dtype="datetime64[D]")
        if count > HORIZON:
            future[:-HORIZON] = item.close[HORIZON:] / item.close[:-HORIZON] - 1
            ends[:-HORIZON] = item.days[HORIZON:]
        parts.append(
            TrendSamples(
                np.full(count, asset), item.days, _trend_columns(item, market), ends, future
            )
        )
    everything = TrendSamples(
        np.concatenate([part.assets for part in parts]),
        np.concatenate([part.days for part in parts]),
        np.concatenate([part.values for part in parts]),
        np.concatenate([part.target_days for part in parts]),
        np.concatenate([part.target_returns for part in parts]),
    )
    complete = everything.select(~np.isnan(everything.values).any(axis=1))
    return complete.select(np.lexsort((complete.assets, complete.days)))  # type: ignore[arg-type]


def _against_usual(values: Array) -> Array:
    """Each value divided by the average of the days before it. Empty values count as usual."""
    result = np.ones(len(values))
    if len(values) > USUAL:
        usual = np.lib.stride_tricks.sliding_window_view(values, USUAL)[:-1].mean(axis=1)
        np.divide(
            values[USUAL:], usual, out=result[USUAL:], where=(usual > 0) & (values[USUAL:] > 0)
        )
    return result


def anomaly_samples(market: MarketData) -> Samples:
    """How far each day is from usual: size of the move, volume, distance from low to high.

    Quiet days count as usual, because only agitated days matter here.
    """
    parts = []
    for asset, item in market.assets.items():
        daily = _change(item.close, 1)
        usual = np.full(len(daily), np.nan)
        usual[1:] = _deviation(daily, USUAL)[:-1]
        move = np.divide(np.abs(daily), usual, out=np.zeros(len(daily)), where=usual > 0)
        volume = np.maximum(_against_usual(item.volume), 1)
        spread = np.maximum(_against_usual((item.high - item.low) / item.raw_close), 1)
        part = Samples(
            np.full(len(daily), asset), item.days, np.column_stack([move, volume, spread])
        )
        parts.append(part.select(np.arange(len(daily)) > USUAL))
    return Samples(
        np.concatenate([part.assets for part in parts]),
        np.concatenate([part.days for part in parts]),
        np.concatenate([part.values for part in parts]),
    )
