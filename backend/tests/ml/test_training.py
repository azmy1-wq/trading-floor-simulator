from datetime import date

import numpy as np
import pytest

from app.modules.explanations import shap_explainer
from app.modules.ml import training, validation
from app.modules.ml.features import TREND_FEATURES, TrendSamples


def make_samples(signal: float, days: int = 600, assets: int = 10) -> TrendSamples:
    """Random variables. The first one announces the result, more or less."""
    random = np.random.default_rng(1)
    count = days * assets
    values = random.normal(size=(count, len(TREND_FEATURES)))
    calendar = np.repeat(
        np.datetime64("2020-01-01", "D") + np.arange(days).astype("timedelta64[D]"), assets
    )
    return TrendSamples(
        assets=np.tile(np.arange(assets), days),
        days=calendar,
        values=values,
        target_days=calendar + np.timedelta64(5, "D"),
        target_returns=signal * values[:, 0] + random.normal(size=count),
    )


END = date(2030, 1, 1)


def test_the_tests_always_follow_the_training_days() -> None:
    samples = make_samples(0)
    folds = list(validation.walk_forward(samples))
    assert len(folds) == validation.FOLDS
    previous = np.datetime64("2020-01-01", "D")
    for train, test in folds:
        assert samples.target_days[train].max() < samples.days[test].min()
        assert samples.days[test].min() > previous
        previous = samples.days[test].max()
    assert previous == samples.days.max()


def test_a_real_signal_is_found_and_noise_is_not() -> None:
    clear = training.train_trend(make_samples(1), END)
    scores = clear.metrics["scores"]
    assert scores["always_same"]["roc_auc"] == 0.5
    assert scores["gradient_boosting"]["roc_auc"] > 0.7
    assert scores["gradient_boosting"]["brier"] < scores["always_same"]["brier"]
    assert clear.importance is not None
    for measure in ("size", "loss"):
        assert max(clear.importance, key=lambda item: item[measure])["name"] == TREND_FEATURES[0]

    noise = training.train_trend(make_samples(0), END).metrics["scores"]
    assert noise["gradient_boosting"]["roc_auc"] == pytest.approx(0.5, abs=0.05)


def test_the_same_data_gives_the_same_model() -> None:
    first, second = (training.train_trend(make_samples(0.2), END) for _ in range(2))
    assert first.checksum == second.checksum
    assert first.metrics == second.metrics
    values = make_samples(0.2).values
    np.testing.assert_array_equal(
        first.fitted.predict_proba(values), second.fitted.predict_proba(values)
    )


def test_training_stops_before_the_date() -> None:
    samples = make_samples(0)
    known = training.learnable(samples, date(2021, 1, 1))
    assert known.target_days.max() == np.datetime64("2020-12-31")


def test_contributions_add_up_to_the_prediction() -> None:
    samples = make_samples(1)
    fitted = training.train_trend(samples, END).fitted
    base, contributions = shap_explainer.explain(fitted, samples.values[:200])
    np.testing.assert_allclose(
        base + contributions.sum(axis=1), fitted.decision_function(samples.values[:200])
    )


def test_too_little_history_is_refused() -> None:
    with pytest.raises(ValueError, match="Not enough price history"):
        training.train_trend(make_samples(0, days=50), END)
