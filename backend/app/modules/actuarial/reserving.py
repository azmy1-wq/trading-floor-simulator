"""Claims reserves: money to keep for accidents that already happened but are not all paid.

Method: Chain Ladder. Past years show how payments grow from one year to the next, and
recent years are supposed to grow in the same way. The margin of error follows Mack (1993).
"""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Reserve:
    # Growth of the total paid, from each year of delay to the next.
    factors: list[float]
    # The triangle, completed.
    completed: list[list[float]]
    paid: list[float]
    final: list[float]
    reserves: list[float]
    total: float
    # Standard error of the total. None when the triangle is too small.
    error: float | None


def check(triangle: list[list[float]]) -> str | None:
    """What is wrong with a triangle of total payments, or None."""
    size = len(triangle)
    if size < 3:
        return "Give at least three years."
    for number, row in enumerate(triangle):
        if len(row) != size - number:
            return f"Line {number + 1} must have {size - number} amounts, and it has {len(row)}."
        if any(value <= 0 for value in row):
            return f"Line {number + 1}: each amount must be positive."
        if any(after < before for before, after in zip(row, row[1:], strict=False)):
            return f"Line {number + 1}: a total paid cannot go down from one year to the next."
    return None


def _variances(triangle: list[list[float]], factors: list[float]) -> list[float]:
    """Spread of the growth around each factor."""
    size = len(triangle)
    result = []
    for delay in range(size - 2):
        rows = triangle[: size - 1 - delay]
        spread = sum(
            row[delay] * (row[delay + 1] / row[delay] - factors[delay]) ** 2 for row in rows
        )
        result.append(spread / (len(rows) - 1))
    # Only one year shows the last step: Mack's rule extends the previous ones.
    last, before = result[-1], result[-2] if size > 3 else result[-1]
    result.append(min(last**2 / before, before, last) if before > 0 else 0.0)
    return result


def chain_ladder(triangle: list[list[float]]) -> Reserve:
    size = len(triangle)
    factors = []
    for delay in range(size - 1):
        rows = triangle[: size - 1 - delay]
        factors.append(sum(row[delay + 1] for row in rows) / sum(row[delay] for row in rows))
    completed = []
    for row in triangle:
        full = list(row)
        for delay in range(len(row) - 1, size - 1):
            full.append(full[-1] * factors[delay])
        completed.append(full)
    paid = [row[-1] for row in triangle]
    final = [row[-1] for row in completed]
    return Reserve(
        factors=factors,
        completed=completed,
        paid=paid,
        final=final,
        reserves=[end - now for end, now in zip(final, paid, strict=True)],
        total=sum(final) - sum(paid),
        error=_error(triangle, completed, factors) if size > 3 else None,
    )


def _error(
    triangle: list[list[float]], completed: list[list[float]], factors: list[float]
) -> float:
    size = len(triangle)
    variances = _variances(triangle, factors)
    relative = [variance / factor**2 for variance, factor in zip(variances, factors, strict=True)]
    # Total of the known amounts behind each factor.
    known = [sum(row[delay] for row in triangle[: size - 1 - delay]) for delay in range(size - 1)]
    total = 0.0
    for year in range(1, size):
        final = completed[year][-1]
        later = sum(completed[other][-1] for other in range(year + 1, size))
        for delay in range(size - 1 - year, size - 1):
            own = relative[delay] * (1 / completed[year][delay] + 1 / known[delay])
            shared = 2 * relative[delay] / known[delay]
            total += final**2 * own + final * later * shared
    return math.sqrt(total)
