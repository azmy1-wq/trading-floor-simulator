from dataclasses import replace

import pytest

from app.modules.agent.policy import Limits, View, plan, read_regime
from app.modules.agent.schemas import Regime, Settings

GOOD = View(asset_id=1, asset_class="stock", probability=0.6, usual=0.55, distance=0.03, rsi=50)
SETTINGS = Settings()
LIMITS = Limits(position=0.25, asset_class=0.6)


def choose(
    view: View,
    regime: Regime = "rising",
    held: dict[int, float] | None = None,
    settings: Settings = SETTINGS,
) -> tuple[str, list[str]]:
    """The action, and the conditions that failed."""
    held = held or {}
    choice = plan(regime, [view], held, dict.fromkeys(held, "stock"), settings, LIMITS)[0]
    return choice.action, [check.name for check in choice.checks if not check.passed]


@pytest.mark.parametrize(
    ("volatility", "distance", "regime"),
    [
        (0.1, 0.02, "rising"),
        (0.1, -0.02, "falling"),
        (0.4, 0.02, "nervous"),
        (float("nan"), 0.02, "nervous"),
        (0.1, float("nan"), "falling"),
    ],
)
def test_the_state_of_the_market(volatility: float, distance: float, regime: str) -> None:
    assert read_regime(volatility, distance) == regime


def test_a_purchase_needs_every_condition() -> None:
    assert choose(GOOD) == ("buy", [])
    cases: list[tuple[View, str]] = [
        (replace(GOOD, probability=0.56), "strong"),
        (replace(GOOD, distance=-0.01), "above_average"),
        (replace(GOOD, was_unusual=True), "usual_day"),
        (replace(GOOD, tone=-0.5, articles=3), "news"),
        (replace(GOOD, just_sold=True), "patience"),
        (replace(GOOD, is_trading=False), "open"),
    ]
    for view, failed in cases:
        assert choose(view) == ("hold", [failed])
    # One article alone says too little.
    assert choose(replace(GOOD, tone=-0.5, articles=1))[0] == "buy"


def test_the_strategy_follows_the_market() -> None:
    assert choose(GOOD, "falling") == ("hold", ["oversold"])
    assert choose(replace(GOOD, rsi=30, distance=-0.1), "falling") == ("buy", [])
    assert choose(GOOD, "nervous") == ("hold", ["calm"])


def test_sales() -> None:
    held = {1: 0.1}
    slightly_weak, weak = replace(GOOD, probability=0.54), replace(GOOD, probability=0.52)
    assert choose(GOOD, held=held)[0] == "hold"
    assert choose(slightly_weak, held=held)[0] == "hold"
    assert choose(weak, held=held)[0] == "sell"
    # More careful when prices move a lot.
    assert choose(slightly_weak, "nervous", held)[0] == "sell"
    assert choose(replace(weak, is_trading=False), held=held) == ("hold", ["open"])


def test_the_best_assets_fill_the_room_first() -> None:
    views = [replace(GOOD, asset_id=n, probability=0.6 + n / 100) for n in range(1, 10)]
    choices = plan("rising", views, {}, {}, Settings(position_share=0.2), LIMITS)
    bought = [choice.view.asset_id for choice in choices if choice.action == "buy"]
    # Three times 20% reach the 60% of the class.
    assert bought == [9, 8, 7]
    others = [replace(view, asset_class=f"class {view.asset_id}") for view in views]
    choices = plan("rising", others, {}, {}, Settings(position_share=0.2), LIMITS)
    assert sum(choice.share for choice in choices) == pytest.approx(0.8)
    # Half the size in a falling market, and never more than the platform allows.
    choices = plan("falling", [replace(GOOD, rsi=20)], {}, {}, SETTINGS, LIMITS)
    assert choices[0].share == pytest.approx(0.05)
    tight = plan("rising", [GOOD], {}, {}, SETTINGS, Limits(position=0.04, asset_class=0.6))
    assert tight[0].share == pytest.approx(0.04)


def test_a_sale_makes_room() -> None:
    weak = replace(GOOD, asset_id=2, probability=0.4)
    choices = plan("rising", [GOOD, weak], {2: 0.85}, {2: "stock"}, SETTINGS, Limits(1, 1))
    assert [choice.action for choice in choices] == ["sell", "buy"]
