"""How the trend model is judged: always on days that come after those it learned from."""

from collections.abc import Callable, Iterator
from typing import Any

import numpy as np
from numpy.typing import NDArray
from sklearn.dummy import DummyClassifier
from sklearn.metrics import accuracy_score, balanced_accuracy_score, brier_score_loss, roc_auc_score

from app.modules.ml.features import Array, TrendSamples

FOLDS = 5
Mask = NDArray[np.bool_]


def walk_forward(samples: TrendSamples, folds: int = FOLDS) -> Iterator[tuple[Mask, Mask]]:
    """Learn from the past, test on the period that follows, move forward, repeat.

    A line whose result was not known yet at the start of the test is left out.
    """
    days = np.unique(samples.days)
    for block in np.array_split(days[len(days) // 2 :], folds):
        yield (
            samples.target_days < block[0],
            (samples.days >= block[0]) & (samples.days <= block[-1]),
        )


def score(rose: Mask, probability: Array) -> dict[str, float]:
    predicted = probability > 0.5
    return {
        "accuracy": float(accuracy_score(rose, predicted)),
        "balanced_accuracy": float(balanced_accuracy_score(rose, predicted)),
        "roc_auc": float(roc_auc_score(rose, probability)),
        "brier": float(brier_score_loss(rose, probability)),
    }


def compare(
    samples: TrendSamples, candidates: dict[str, Callable[[], Any]]
) -> tuple[dict[str, dict[str, float]], list[dict[str, Any]]]:
    """Every candidate on the same test days. Returns average scores and the test periods."""
    rose = samples.target_returns > 0
    builders = {"always_same": lambda: DummyClassifier(strategy="prior"), **candidates}
    scores: dict[str, list[dict[str, float]]] = {name: [] for name in builders}
    periods: list[dict[str, Any]] = []
    for train, test in walk_forward(samples):
        for name, build in builders.items():
            fitted = build().fit(samples.values[train], rose[train])
            chances = fitted.predict_proba(samples.values[test])[:, 1]
            scores[name].append(score(rose[test], chances))
        days = samples.days[test]
        periods.append({"start": str(days.min()), "end": str(days.max()), "rows": int(test.sum())})
    weights = [period["rows"] for period in periods]
    averages = {
        name: {
            measure: float(np.average([part[measure] for part in parts], weights=weights))
            for measure in parts[0]
        }
        for name, parts in scores.items()
    }
    return averages, periods
