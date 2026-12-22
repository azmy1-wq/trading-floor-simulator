"""Exact Shapley values: a fair split of a result between its causes.

The result is calculated for every combination of causes. The share of a cause
is its average effect when it is added to each group of the others. The shares
add up exactly to the difference between "all causes" and "none".
"""

from collections.abc import Callable
from math import factorial

import numpy as np
from numpy.typing import NDArray


def split(causes: int, outcome: Callable[[tuple[bool, ...]], list[float]]) -> NDArray[np.float64]:
    """One line per cause, one column per value of the outcome."""
    results = np.array(
        [
            outcome(tuple(bool(group >> cause & 1) for cause in range(causes)))
            for group in range(2**causes)
        ],
        dtype=np.float64,
    )
    shares = np.zeros((causes, results.shape[1]))
    for cause in range(causes):
        for group in range(2**causes):
            if group >> cause & 1:
                continue
            size = group.bit_count()
            weight = factorial(size) * factorial(causes - size - 1) / factorial(causes)
            shares[cause] += weight * (results[group | 1 << cause] - results[group])
    return shares
