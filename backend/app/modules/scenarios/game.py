"""Plays a split of the money through the weeks of a scenario. No database here."""

from collections.abc import Sequence
from itertools import accumulate

from app.modules.scenarios.schemas import Outcome, Split, Week

ASSETS = ("shares", "bonds", "gold")
ALL_SHARES = Split(shares=1, bonds=0, gold=0)
EQUAL_PARTS = Split(shares=1 / 3, bonds=1 / 3, gold=1 / 3)


def play(
    weeks: Sequence[Week], splits: Sequence[Split | None], cash: float, cost_rate: float
) -> tuple[list[float], float]:
    """Value at the start and after each week played, and the costs paid.

    A split is applied before its week. None leaves the holdings as they are.
    """
    values, costs = [cash], 0.0
    held = dict.fromkeys(ASSETS, 0.0)
    for week, split in zip(weeks, splits, strict=False):
        if split is not None:
            total = cash + sum(held.values())
            wanted = {name: total * getattr(split, name) for name in ASSETS}
            cost = cost_rate * sum(abs(wanted[name] - held[name]) for name in ASSETS)
            # Costs come out of every part alike, so that nobody ends below zero cash.
            kept = 1 - cost / total
            held = {name: amount * kept for name, amount in wanted.items()}
            cash = total * kept - sum(held.values())
            costs += cost
        held = {name: amount * (1 + getattr(week, name)) for name, amount in held.items()}
        values.append(cash + sum(held.values()))
    return values, costs


def largest_fall(values: Sequence[float]) -> float:
    return max(
        1 - value / peak for value, peak in zip(values, accumulate(values, max), strict=True)
    )


def judge(weeks: Sequence[Week], splits: Sequence[Split], cash: float, cost_rate: float) -> Outcome:
    values, costs = play(weeks, splits, cash, cost_rate)
    once: list[Split | None] = [None] * (len(weeks) - 1)
    shares, _ = play(weeks, [ALL_SHARES, *once], cash, cost_rate)
    equal, _ = play(weeks, [EQUAL_PARTS, *once], cash, cost_rate)
    result, reference = values[-1] / cash - 1, shares[-1] / cash - 1
    return Outcome(
        result=result,
        shares_only=reference,
        equal_parts=equal[-1] / cash - 1,
        largest_fall=largest_fall(values),
        shares_largest_fall=largest_fall(shares),
        costs=costs,
        passed=result >= reference / 2,
    )
