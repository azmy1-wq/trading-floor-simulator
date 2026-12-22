"""Training of the two models that learn from prices."""

import hashlib
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import date
from typing import Any

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier, IsolationForest
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from app.modules.explanations import shap_explainer
from app.modules.ml import validation
from app.modules.ml.features import (
    ANOMALY_FEATURES,
    HORIZON,
    TREND_FEATURES,
    USUAL,
    Samples,
    TrendSamples,
)

SEED = 42
# Small trees and many days per leaf: prices are mostly noise, and a freer model learns the noise.
TREND_SETTINGS = {
    "max_iter": 120,
    "learning_rate": 0.03,
    "max_leaf_nodes": 8,
    "min_samples_leaf": 200,
    "l2_regularization": 1.0,
}
ANOMALY_SETTINGS = {"n_estimators": 200, "contamination": 0.01}
# A usual rule to compare with: a move above three standard deviations.
RULE = 3.0
SMALLEST = 1000


@dataclass
class Trained:
    fitted: Any
    algorithm: str
    settings: dict[str, Any]
    features: list[str]
    metrics: dict[str, Any]
    samples: Samples
    checksum: str
    # Importance of each variable, when the model is explained as a whole.
    importance: list[dict[str, Any]] | None = None


def _checksum(*arrays: Any) -> str:
    digest = hashlib.sha256()
    for array in arrays:
        digest.update(np.ascontiguousarray(array).tobytes())
    return digest.hexdigest()


def _require(samples: Samples) -> None:
    if len(samples.days) < SMALLEST:
        raise ValueError(
            f"Not enough price history to train a model: {len(samples.days)} lines, "
            f"{SMALLEST} needed. Import more data or reduce the number of replayed days."
        )


def _boosting() -> HistGradientBoostingClassifier:
    return HistGradientBoostingClassifier(**TREND_SETTINGS, early_stopping=False, random_state=SEED)


def _logistic() -> Any:
    return make_pipeline(StandardScaler(), LogisticRegression())


def learnable(samples: TrendSamples, until: date) -> TrendSamples:
    """The lines whose result was known before the date."""
    return samples.select(samples.target_days < np.datetime64(until, "D"))


def train_trend(samples: TrendSamples, until: date) -> Trained:
    known = learnable(samples, until)
    _require(known)
    scores, periods = validation.compare(
        known, {"logistic_regression": _logistic, "gradient_boosting": _boosting}
    )
    rose = known.target_returns > 0
    # The second opinion needs days that the model did not learn from.
    train, test = list(validation.walk_forward(known))[-1]
    judge = _boosting().fit(known.values[train], rose[train])
    losses = shap_explainer.permutation_loss(judge, known.values[test], rose[test], SEED)
    fitted = _boosting().fit(known.values, rose)
    sizes = shap_explainer.importance(fitted, known.values)
    return Trained(
        fitted=fitted,
        algorithm="gradient_boosting",
        settings={**TREND_SETTINGS, "seed": SEED, "horizon_days": HORIZON},
        features=TREND_FEATURES,
        metrics={"scores": scores, "periods": periods, "up_share": float(rose.mean())},
        samples=known,
        checksum=_checksum(known.assets, known.days, known.values, known.target_returns),
        importance=[
            {"name": name, "size": float(size), "loss": float(loss)}
            for name, size, loss in zip(TREND_FEATURES, sizes, losses, strict=True)
        ],
    )


def trial(samples: TrendSamples, until: date) -> Iterator[tuple[int, date, float, float]]:
    """The predictions behind the scores: asset, day, probability, usual share of rises."""
    known = learnable(samples, until)
    rose = known.target_returns > 0
    for train, test in validation.walk_forward(known):
        chances = (
            _boosting().fit(known.values[train], rose[train]).predict_proba(known.values[test])
        )
        usual = float(rose[train].mean())
        for asset, day, chance in zip(
            known.assets[test].tolist(), known.days[test].tolist(), chances[:, 1], strict=True
        ):
            yield asset, day, float(chance), usual


def train_anomalies(samples: Samples, until: date) -> Trained:
    known = samples.select(samples.days < np.datetime64(until, "D"))
    _require(known)
    fitted = IsolationForest(**ANOMALY_SETTINGS, random_state=SEED).fit(known.values)
    flagged = fitted.predict(known.values) == -1
    rule = known.values[:, 0] > RULE
    return Trained(
        fitted=fitted,
        algorithm="isolation_forest",
        settings={**ANOMALY_SETTINGS, "seed": SEED, "usual_days": USUAL, "rule": RULE},
        features=ANOMALY_FEATURES,
        metrics={
            "days": len(flagged),
            "flagged": int(flagged.sum()),
            "rule_flagged": int(rule.sum()),
            "both_flagged": int((flagged & rule).sum()),
        },
        samples=known,
        checksum=_checksum(known.assets, known.days, known.values),
    )
