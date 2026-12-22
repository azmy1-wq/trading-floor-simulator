"""Splits a portfolio between assets: the least risk, tilted by the predictions.

The weights minimise  aversion / 2 x variance - expected gain,  inside the limits.
Variance alone would keep everything in cash, so the invested part is fixed.
"""

from dataclasses import dataclass
from statistics import NormalDist

import numpy as np
from numpy.typing import NDArray

Array = NDArray[np.float64]

NORMAL = NormalDist()
# Part of the covariances replaced by zero: past links between assets are partly chance.
SHRINKAGE = 0.2
# Smaller weights are not worth their fees. They stay in cash.
SMALLEST = 0.01


def expected_return(probability: float, usual: float, deviation: float) -> float:
    """Return above the usual one that the prediction implies, if returns were normal.

    A rise with probability p means an average return of `deviation` x inverse normal(p).
    """
    return deviation * (NORMAL.inv_cdf(probability) - NORMAL.inv_cdf(usual))


def covariance(returns: Array) -> Array:
    """Of daily returns, one column per asset."""
    raw = np.atleast_2d(np.cov(returns, rowvar=False))
    result: Array = (1 - SHRINKAGE) * raw + SHRINKAGE * np.diag(np.diag(raw))
    return result


@dataclass(frozen=True)
class Bounds:
    # Largest weight of each asset.
    highest: Array
    # Members of each class, and the largest weight of a class.
    classes: list[NDArray[np.int64]]
    class_limit: float
    invested: float


def optimise(expected: Array, risk: Array, aversion: float, bounds: Bounds) -> Array:
    """Weights of the assets. What is missing to 1 stays in cash."""
    # Slow to load, and only a recommendation needs it.
    from scipy.optimize import minimize

    # Limits can be too tight to invest everything.
    room = sum(
        min(float(bounds.highest[members].sum()), bounds.class_limit) for members in bounds.classes
    )
    invested = min(bounds.invested, room)
    # Daily figures are tiny: in yearly ones, the solver sees the differences.
    gain, spread = expected * 252, risk * 252
    start = np.zeros(len(expected))
    for members in bounds.classes:
        part = bounds.highest[members]
        if part.sum() > 0:
            start[members] = part * min(1.0, bounds.class_limit / float(part.sum()))
    if start.sum() > 0:
        start *= invested / start.sum()
    result = minimize(
        lambda w: aversion / 2 * w @ spread @ w - gain @ w,
        start,
        jac=lambda w: aversion * spread @ w - gain,
        bounds=[(0.0, float(high)) for high in bounds.highest],
        constraints=[
            {"type": "eq", "fun": lambda w: w.sum() - invested, "jac": lambda w: np.ones(len(w))},
            *(
                {
                    "type": "ineq",
                    "fun": lambda w, m=members: bounds.class_limit - w[m].sum(),
                    "jac": lambda w, m=members: -np.isin(np.arange(len(w)), m).astype(float),
                }
                for members in bounds.classes
                # A limit that cannot be reached would repeat the first condition.
                if min(invested, float(bounds.highest[members].sum())) > bounds.class_limit
            ),
        ],
        method="SLSQP",
        options={"maxiter": 500, "ftol": 1e-10},
    )
    if not result.success:
        raise ArithmeticError(f"No solution: {result.message}")
    weights = np.clip(result.x, 0.0, bounds.highest)
    weights[weights < SMALLEST] = 0.0
    return np.asarray(weights, dtype=np.float64)
