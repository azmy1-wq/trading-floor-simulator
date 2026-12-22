from app.modules.learning.grading import Holding, Work, grade
from app.modules.learning.schemas import Rule

RULES = [
    Rule(name="min_positions", level=2),
    Rule(name="min_classes", level=2),
    Rule(name="min_invested", level=0.5),
    Rule(name="max_position", level=0.3),
    Rule(name="max_value_at_risk", level=0.01),
    Rule(name="all_protected"),
]


def failed(*holdings: Holding, risk: float | None = 0.01) -> list[str]:
    work = Work(holdings=holdings, total=1000, value_at_risk=risk)
    return [result.name for result in grade(RULES, work) if not result.met]


def test_each_rule() -> None:
    share, bond = Holding("stock", 300, True), Holding("bond", 200, True)
    assert failed(share, bond) == []
    assert failed(share, Holding("bond", 199, True)) == ["min_invested"]
    assert failed(Holding("stock", 301, True), bond) == ["max_position"]
    assert failed(share, Holding("stock", 200, False)) == ["min_classes", "all_protected"]
    assert failed(share, bond, risk=0.011) == ["max_value_at_risk"]
    # Without price history, the risk is unknown: it cannot pass.
    assert failed(share, bond, risk=None) == ["max_value_at_risk"]


def test_an_empty_portfolio_passes_nothing() -> None:
    assert len(failed(risk=0.0)) == len(RULES)
