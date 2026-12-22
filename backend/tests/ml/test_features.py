import dataclasses

import numpy as np
import pytest
from sqlalchemy.orm import Session

from app.modules.ml import features
from app.modules.ml.features import History, MarketData, Series


@pytest.fixture
def market(session: Session, history: None) -> MarketData:
    return features.load_market(session)


def cut(market: MarketData, day: np.datetime64) -> MarketData:
    """The same market, known only until a day."""

    def shorten(item: History) -> History:
        kept = item.days <= day
        return History(*(getattr(item, field.name)[kept] for field in dataclasses.fields(item)))

    def shorten_series(item: Series) -> Series:
        return Series(item.days[item.days <= day], item.values[item.days <= day])

    return MarketData(
        assets={asset: shorten(item) for asset, item in market.assets.items()},
        reference=shorten(market.reference),
        rate=shorten_series(market.rate),
        fear=shorten_series(market.fear),
        is_synthetic=market.is_synthetic,
    )


def test_no_variable_uses_the_future(market: MarketData) -> None:
    day = market.reference.days[-100]
    for build in (features.trend_samples, features.anomaly_samples):
        complete, known = build(market), build(cut(market, day))
        same = complete.select(complete.days <= day)
        assert len(known.days) == len(same.days) > 1000
        np.testing.assert_allclose(known.values, same.values, rtol=1e-9)


def test_results_and_variables_match_the_prices(market: MarketData) -> None:
    samples = features.trend_samples(market)
    line = 5000
    item = market.assets[int(samples.assets[line])]
    at = int(np.flatnonzero(item.days == samples.days[line])[0])
    names = features.TREND_FEATURES
    row = dict(zip(names, samples.values[line], strict=True))
    assert row["return_5"] == pytest.approx(item.close[at] / item.close[at - 5] - 1)
    assert row["distance_50"] == pytest.approx(
        item.close[at] / item.close[at - 49 : at + 1].mean() - 1
    )
    assert samples.target_returns[line] == pytest.approx(item.close[at + 5] / item.close[at] - 1)
    assert samples.target_days[line] == item.days[at + 5]


def test_an_economic_figure_counts_from_its_publication(market: MarketData) -> None:
    market.fear = Series(np.array(["2020-01-01"], dtype="datetime64[D]"), np.array([10.0]))
    latest = market.reference.days[-1]
    market.fear = Series(np.append(market.fear.days, latest), np.array([10.0, 99.0]))
    samples = features.trend_samples(market)
    fear = samples.values[:, features.TREND_FEATURES.index("fear_index")]
    assert set(fear[samples.days < latest]) == {10.0}
    assert set(fear[samples.days == latest]) == {99.0}
