"""The model of bad loans: from the economy of a country to the bad loan ratio of its banks.

The model in use is linear. It gives sensible answers for shocks stronger than those it
learned from, which a stress test needs. A model made of trees cannot: beyond the worst
year it has seen, its answer no longer moves.
"""

import hashlib
import logging
from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Any

import httpx
import numpy as np
from sklearn.dummy import DummyRegressor
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from sqlalchemy.orm import Session

from app.modules.explanations.models import SHAP, Explanation
from app.modules.ml import registry
from app.modules.ml.features import Array
from app.modules.ml.models import ModelVersion
from app.modules.stress import macro_data
from app.modules.stress.macro_data import VARIABLES, Panel

logger = logging.getLogger(__name__)

SEED = 42
FOLDS = 5
SMALLEST = 200
# A larger jump in one year comes from a new definition or a rescue, not from borrowers.
LARGEST_CHANGE = 1.5
LARGEST_RATE_CHANGE = 0.20
# Share of the country-years, the worst ones, that describe a crisis of each strength.
SEVERITIES = {"10": 0.10, "20": 0.05, "100": 0.01}

CANDIDATES: dict[str, Callable[[], Any]] = {
    "no_change": lambda: DummyRegressor(strategy="constant", constant=0.0),
    # Economic sense is imposed: no bad news may reduce bad loans.
    "linear": lambda: LinearRegression(positive=True),
    "gradient_boosting": lambda: HistGradientBoostingRegressor(
        max_iter=100, learning_rate=0.05, max_leaf_nodes=8, min_samples_leaf=20, random_state=SEED
    ),
}


def _clean(panel: Panel) -> Panel:
    return panel.select(
        (np.abs(panel.target) < LARGEST_CHANGE) & (np.abs(panel.values[:, 2]) < LARGEST_RATE_CHANGE)
    )


def _ratio(log_odds: Array) -> Array:
    return np.asarray(100 / (1 + np.exp(-log_odds)), dtype=np.float64)


def _root_error(panel: Panel, change: Array) -> float:
    """Usual size of the error on the bad loan ratio, in points."""
    errors = _ratio(panel.previous + change) - _ratio(panel.previous + panel.target)
    return float(np.sqrt(np.mean(errors**2)))


def _folds(panel: Panel) -> list[tuple[Any, Any]]:
    """Learn from the past years, test on the next ones."""
    calendar = np.unique(panel.years)
    return [
        (panel.years < block[0], (panel.years >= block[0]) & (panel.years <= block[-1]))
        for block in np.array_split(calendar[len(calendar) // 2 :], FOLDS)
    ]


def _score(panel: Panel, change: Array) -> dict[str, float]:
    return {
        "error": _root_error(panel, change),
        # Share of the changes that the model explains, on years it did not see.
        "r2": float(1 - np.sum((change - panel.target) ** 2) / np.sum(panel.target**2)),
    }


def _compare(panel: Panel) -> tuple[dict[str, dict[str, float]], list[dict[str, Any]]]:
    """Scores over all the tested years, then those of the linear model for each period."""
    predicted = {name: np.full(len(panel.target), np.nan) for name in CANDIDATES}
    for train, test in _folds(panel):
        for name, build in CANDIDATES.items():
            fitted = build().fit(panel.values[train], panel.target[train])
            predicted[name][test] = fitted.predict(panel.values[test])
    tested = ~np.isnan(predicted["linear"])
    judged = panel.select(tested)
    scores = {name: _score(judged, change[tested]) for name, change in predicted.items()}
    periods = [
        {
            "start": int(panel.years[test].min()),
            "end": int(panel.years[test].max()),
            "rows": int(test.sum()),
            "no_change_error": _root_error(panel.select(test), predicted["no_change"][test]),
            **_score(panel.select(test), predicted["linear"][test]),
        }
        for _, test in _folds(panel)
    ]
    return scores, periods


def _importance(panel: Panel, fitted: Any) -> list[dict[str, Any]]:
    # For a linear model, the SHAP value is the weight times the distance to the average.
    effects = np.abs(fitted.coef_ * (panel.values - panel.values.mean(axis=0))).mean(axis=0)
    train, test = _folds(panel)[-1]
    judge = CANDIDATES["linear"]().fit(panel.values[train], panel.target[train])
    judged = panel.select(test)
    reference = _root_error(judged, judge.predict(judged.values))
    random = np.random.default_rng(SEED)
    result = []
    for column, name in enumerate(VARIABLES):
        errors = []
        for _ in range(20):
            shuffled = judged.values.copy()
            shuffled[:, column] = random.permutation(shuffled[:, column])
            errors.append(_root_error(judged, judge.predict(shuffled)))
        result.append(
            {
                "name": name,
                "size": float(effects[column]),
                "loss": float(np.mean(errors) - reference),
            }
        )
    return result


def _crises(panel: Panel) -> dict[str, dict[str, Any]]:
    """Average state of the economy in the years when bad loans rose the most."""
    rise = _ratio(panel.previous + panel.target) - _ratio(panel.previous)
    order = np.argsort(-rise, kind="stable")
    crises = {}
    for name, share in SEVERITIES.items():
        worst = order[: max(5, round(len(order) * share))]
        means = np.maximum(panel.values[worst, :3].mean(axis=0), 0)
        crises[name] = {
            **{variable: float(mean) for variable, mean in zip(VARIABLES[:3], means, strict=True)},
            "cases": len(worst),
            "npl_rise": float(rise[worst].mean()),
        }
    return crises


def learn(panel: Panel) -> dict[str, Any]:
    """Everything a version needs: settings, results of the tests, importance."""
    panel = _clean(panel)
    if len(panel.target) < SMALLEST:
        raise ValueError(f"Only {len(panel.target)} complete country-years: {SMALLEST} needed.")
    fitted = CANDIDATES["linear"]().fit(panel.values, panel.target)
    weights = dict(zip(VARIABLES, map(float, fitted.coef_), strict=True))
    scores, periods = _compare(panel)
    digest = hashlib.sha256()
    for array in (panel.years, panel.values, panel.target):
        digest.update(np.ascontiguousarray(array).tobytes())
    return {
        "panel": panel,
        "checksum": digest.hexdigest(),
        "settings": {
            "weights": {name: weights[name] for name in VARIABLES[:3]},
            # What is left of an excess after one year.
            "persistence": min(max(1 - weights["starting_level"], 0.0), 1.0),
        },
        "metrics": {
            "scores": scores,
            "periods": periods,
            "countries": len(set(panel.countries)),
            "crises": _crises(panel),
        },
        "importance": _importance(panel, fitted),
    }


def is_due(version: ModelVersion | None) -> bool:
    """Missing, or built on invented figures that real ones could now replace."""
    return version is None or (version.dataset is not None and version.dataset.is_synthetic)


def update(session: Session, retrain: bool) -> bool:
    """Train the model if needed. Real figures are never replaced by invented ones."""
    version = registry.active_version(session, registry.BAD_LOANS)
    if not retrain and not is_due(version):
        return False
    is_synthetic = False
    try:
        with httpx.Client(timeout=60, follow_redirects=True) as client:
            series = macro_data.fetch(client, datetime.now(UTC).year)
        result = learn(macro_data.to_panel(series))
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        logger.warning("World Bank: %s", error)
        if version is not None:
            return False
        is_synthetic = True
        result = learn(macro_data.to_panel(macro_data.simulate()))
    panel = result["panel"]
    dataset = registry.save_dataset(
        session,
        registry.BAD_LOANS,
        checksum=result["checksum"],
        description=f"Yearly figures of {result['metrics']['countries']} countries",
        first_day=date(int(panel.years.min()), 1, 1),
        last_day=date(int(panel.years.max()), 12, 31),
        row_count=len(panel.target),
        is_synthetic=is_synthetic,
    )
    saved = registry.add_version(
        session,
        registry.BAD_LOANS,
        dataset_id=dataset.id,
        algorithm="linear",
        settings=result["settings"],
        features=VARIABLES,
        metrics=result["metrics"],
    )
    session.add(
        Explanation(model_version_id=saved.id, method=SHAP, contributions=result["importance"])
    )
    return True
