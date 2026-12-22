"""Marks quizzes and exercises. No database here."""

from collections.abc import Sequence
from dataclasses import dataclass

from app.modules.learning.schemas import Rule, RuleResult

# Share of right answers that passes a quiz.
PASS_SCORE = 0.75


@dataclass(frozen=True)
class Holding:
    asset_class: str
    value: float
    is_protected: bool


@dataclass(frozen=True)
class Work:
    """The portfolio of an exercise, at current prices."""

    holdings: Sequence[Holding]
    total: float
    # Share of the portfolio. None when the price history is too short.
    value_at_risk: float | None


def _measure(name: str, work: Work) -> float | None:
    values = [holding.value for holding in work.holdings]
    match name:
        case "min_positions":
            return len(values)
        case "min_classes":
            return len({holding.asset_class for holding in work.holdings})
        case "min_invested":
            return sum(values) / work.total
        case "max_position":
            return max(values, default=0.0) / work.total
        case "max_value_at_risk":
            return work.value_at_risk
        case "all_protected":
            return sum(holding.is_protected for holding in work.holdings)
    raise ValueError(f"Unknown rule: {name}")


def grade(rules: Sequence[Rule], work: Work) -> list[RuleResult]:
    results = []
    for rule in rules:
        value = _measure(rule.name, work)
        level = rule.level if rule.level is not None else float(max(len(work.holdings), 1))
        if value is None or not work.holdings:
            # An empty portfolio has no risk, but shows nothing.
            met = False
        elif rule.name.startswith("max_"):
            met = value <= level
        else:
            met = value >= level
        results.append(RuleResult(name=rule.name, value=value, level=level, met=met))
    return results
