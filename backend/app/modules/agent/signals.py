"""Reads what the agent looks at: prices, predictions, unusual days and news."""

from bisect import bisect_left
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta

import numpy as np
from numpy.typing import NDArray
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.agent.policy import STRATEGIES, View, read_regime
from app.modules.agent.schemas import MarketState, Regime
from app.modules.analysis import indicators
from app.modules.market import replay
from app.modules.market.models import Asset, PriceBar
from app.modules.ml import registry
from app.modules.ml.models import ModelVersion
from app.modules.news.models import NewsArticle, news_assets
from app.modules.predictions.models import Anomaly, Prediction, TrialPrediction
from app.modules.predictions.service import current_model
from app.modules.sentiment.models import NewsSentiment

Array = NDArray[np.float64]

NEWS_DAYS = 7


@dataclass
class History:
    """Past days of an asset, in order."""

    symbol: str
    asset_class: str
    days: list[date]
    open: Array
    low: Array
    close: Array
    distance: Array
    rsi: Array


@dataclass
class Book:
    """Everything known before a market day."""

    version: ModelVersion
    # Days of the market, and its two measures on each of them.
    calendar: list[date]
    volatility: Array
    market_distance: Array
    assets: dict[int, History]
    # Chance of a rise, usual share of rises and id of the prediction.
    chances: dict[tuple[int, date], tuple[float, float, int | None]]
    unusual: set[tuple[int, date]]
    tones: dict[int, tuple[float, int]] = field(default_factory=dict)

    def regime(self, index: int) -> Regime:
        return read_regime(float(self.volatility[index]), float(self.market_distance[index]))

    def view(
        self,
        asset_id: int,
        day: date,
        *,
        just_sold: bool = False,
        is_trading: bool = True,
        with_news: bool = False,
    ) -> View | None:
        """An asset at the close of a day. None without a prediction made that day.

        `with_news` only fits the last day: articles of earlier days are not kept apart.
        """
        chance = self.chances.get((asset_id, day))
        history = self.assets[asset_id]
        index = bisect_left(history.days, day)
        if chance is None or index == len(history.days) or history.days[index] != day:
            return None
        tone, articles = self.tones.get(asset_id, (0.0, 0)) if with_news else (0.0, 0)
        return View(
            asset_id=asset_id,
            asset_class=history.asset_class,
            probability=chance[0],
            usual=chance[1],
            distance=float(history.distance[index]),
            rsi=float(history.rsi[index]),
            was_unusual=(asset_id, day) in self.unusual,
            tone=tone,
            articles=articles,
            just_sold=just_sold,
            is_trading=is_trading,
        )


def _measure_market(close: Array) -> tuple[Array, Array]:
    """Volatility over 20 days, per year, and gap with the 200-day average."""
    returns = np.full(len(close), np.nan)
    returns[1:] = close[1:] / close[:-1] - 1
    volatility = np.full(len(close), np.nan)
    if len(close) > 20:
        windows = np.lib.stride_tricks.sliding_window_view(returns, 20)
        volatility[19:] = windows.std(axis=1, ddof=1) * np.sqrt(252)
    return volatility, close / indicators.moving_average(close, 200) - 1


def read_market(session: Session, today: date) -> MarketState | None:
    """The state of the market at its last close."""
    rows = session.execute(
        select(PriceBar.bar_date, PriceBar.adjusted_close)
        .join(Asset, Asset.id == PriceBar.asset_id)
        .where(Asset.symbol == replay.CALENDAR_SYMBOL, PriceBar.bar_date < today)
        .order_by(PriceBar.bar_date.desc())
        .limit(200)
    ).all()
    if not rows:
        return None
    measures = _measure_market(np.array([float(row.adjusted_close) for row in reversed(rows)]))
    volatility, distance = (float(values[-1]) for values in measures)
    regime = read_regime(volatility, distance)
    return MarketState(
        as_of=rows[0].bar_date,
        regime=regime,
        strategy=STRATEGIES[regime],
        volatility=None if np.isnan(volatility) else volatility,
        distance=None if np.isnan(distance) else distance,
    )


def _load_prices(session: Session, before: date) -> dict[int, tuple[Asset, list[PriceBar]]]:
    assets = {
        asset.id: asset
        for asset in session.scalars(select(Asset).where(Asset.asset_class != "bond")).unique()
    }
    bars: dict[int, list[PriceBar]] = defaultdict(list)
    for bar in session.execute(
        select(
            PriceBar.asset_id,
            PriceBar.bar_date,
            PriceBar.open,
            PriceBar.low,
            PriceBar.close,
            PriceBar.adjusted_close,
        )
        .where(PriceBar.asset_id.in_(assets), PriceBar.bar_date < before)
        .order_by(PriceBar.asset_id, PriceBar.bar_date)
    ):
        bars[bar.asset_id].append(bar)  # type: ignore[arg-type]
    return {asset_id: (assets[asset_id], rows) for asset_id, rows in bars.items()}


def _load_chances(
    session: Session, version: ModelVersion, before: date
) -> dict[tuple[int, date], tuple[float, float, int | None]]:
    """Days of the replay, and the days on which the model was tested during its training."""
    usual = float(version.metrics["up_share"])
    chances: dict[tuple[int, date], tuple[float, float, int | None]] = {
        (row.asset_id, row.as_of): (row.probability, row.usual, None)
        for row in session.execute(
            select(
                TrialPrediction.asset_id,
                TrialPrediction.as_of,
                TrialPrediction.probability,
                TrialPrediction.usual,
            ).where(TrialPrediction.model_version_id == version.id, TrialPrediction.as_of < before)
        )
    }
    for row in session.execute(
        select(Prediction.id, Prediction.asset_id, Prediction.as_of, Prediction.probability).where(
            Prediction.model_version_id == version.id, Prediction.as_of < before
        )
    ):
        chances[row.asset_id, row.as_of] = (row.probability, usual, row.id)
    return chances


def _load_tones(session: Session, before: date) -> dict[int, tuple[float, int]]:
    """Articles of the last week of the simulation. Later ones are still in the future."""
    version = registry.active_version(session, registry.TONE)
    if version is None:
        return {}
    scores: dict[int, list[float]] = defaultdict(list)
    for asset_id, score in session.execute(
        select(news_assets.c.asset_id, NewsSentiment.score)
        .join(NewsArticle, NewsArticle.id == news_assets.c.article_id)
        .join(NewsSentiment, NewsSentiment.article_id == NewsArticle.id)
        .where(
            NewsSentiment.model_version_id == version.id,
            NewsArticle.is_visible,
            NewsArticle.published_at < before,
            NewsArticle.published_at >= before - timedelta(days=NEWS_DAYS),
        )
    ):
        scores[asset_id].append(float(score))
    return {asset: (sum(values) / len(values), len(values)) for asset, values in scores.items()}


def load(session: Session) -> Book | None:
    """What is known at the simulated date. None without a usable model."""
    current = current_model(session)
    if current is None:
        return None
    version, today = current
    prices = _load_prices(session, today)
    reference = next(
        (rows for asset, rows in prices.values() if asset.symbol == replay.CALENDAR_SYMBOL), None
    )
    if not reference:
        return None
    close = np.array([float(row.adjusted_close) for row in reference])
    volatility, distance = _measure_market(close)
    assets = {}
    for asset_id, (asset, rows) in prices.items():
        if not asset.is_active:
            continue
        adjusted = np.array([float(row.adjusted_close) for row in rows])
        assets[asset_id] = History(
            symbol=asset.symbol,
            asset_class=asset.asset_class,
            days=[row.bar_date for row in rows],
            open=np.array([float(row.open) for row in rows]),
            low=np.array([float(row.low) for row in rows]),
            close=np.array([float(row.close) for row in rows]),
            distance=adjusted / indicators.moving_average(adjusted, 50) - 1,
            rsi=indicators.rsi(adjusted),
        )
    anomaly = registry.active_version(session, registry.ANOMALY)
    unusual = set()
    if anomaly is not None:
        unusual = {
            (asset_id, day)
            for asset_id, day in session.execute(
                select(Anomaly.asset_id, Anomaly.detected_for).where(
                    Anomaly.model_version_id == anomaly.id, Anomaly.detected_for < today
                )
            )
        }
    return Book(
        version=version,
        calendar=[row.bar_date for row in reference],
        volatility=volatility,
        market_distance=distance,
        assets=assets,
        chances=_load_chances(session, version, today),
        unusual=unusual,
        tones=_load_tones(session, today),
    )
