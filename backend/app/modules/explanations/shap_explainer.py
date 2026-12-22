"""SHAP values: how much each variable moved a prediction away from the average answer.

They are in log-odds, the scale on which the model adds things up. The base
value plus the contributions gives exactly the model's answer.
"""

from typing import Any

import numpy as np
from sklearn.metrics import roc_auc_score

from app.modules.ml.features import Array


def explain(classifier: Any, values: Array) -> tuple[float, Array]:
    """The base value, and one contribution per line and variable."""
    import shap  # slow to load, and only the worker needs it

    result = shap.TreeExplainer(classifier)(values)
    return float(np.ravel(result.base_values)[0]), np.asarray(result.values, dtype=np.float64)


def importance(classifier: Any, values: Array) -> Array:
    """Average size of the contribution of each variable."""
    return np.asarray(np.abs(explain(classifier, values)[1]).mean(axis=0), dtype=np.float64)


def permutation_loss(classifier: Any, values: Array, rose: Any, seed: int) -> Array:
    """Second opinion: quality lost (ROC-AUC) when one variable is shuffled."""
    random = np.random.default_rng(seed)
    reference = roc_auc_score(rose, classifier.predict_proba(values)[:, 1])
    losses = []
    for column in range(values.shape[1]):
        scores = []
        for _ in range(5):
            shuffled = values.copy()
            shuffled[:, column] = random.permutation(shuffled[:, column])
            scores.append(roc_auc_score(rose, classifier.predict_proba(shuffled)[:, 1]))
        losses.append(reference - float(np.mean(scores)))
    return np.array(losses)
