"""How the agent decides. No database here: the worker and the test on past prices share it.

The state of the market chooses the strategy. The strategy is a list of conditions, and
every condition is kept with the decision, so that a decision can always be explained.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field

from app.modules.agent.schemas import Action, Check, Regime, Settings, StrategyName

# Volatility of the S&P 500 over 20 days, per year.
NERVOUS = 0.25
# RSI under which a price has fallen a lot.
OVERSOLD = 40.0
# Average tone of the recent articles, from -1 to 1.
BAD_TONE = -0.2
MIN_ARTICLES = 2
STRATEGIES: dict[Regime, StrategyName] = {
    "rising": "follow",
    "falling": "rebound",
    "nervous": "protect",
}
# Purchases are smaller when the market falls.
SIZE = {"follow": 1.0, "rebound": 0.5, "protect": 0.0}


def read_regime(volatility: float, distance: float) -> Regime:
    """`distance`: gap between the S&P 500 and its 200-day average."""
    # An empty value (too little history) is treated with caution.
    if not volatility < NERVOUS:
        return "nervous"
    return "rising" if distance > 0 else "falling"


@dataclass(frozen=True)
class View:
    """What the agent knows about an asset at the close of the day before."""

    asset_id: int
    asset_class: str
    # Chance of a rise given by the model, and the usual share of rises.
    probability: float
    usual: float
    # Gap between the price and its 50-day average.
    distance: float
    rsi: float
    was_unusual: bool = False
    # Average tone and number of recent articles.
    tone: float = 0.0
    articles: int = 0
    # The agent sold this asset a few days ago.
    just_sold: bool = False
    is_trading: bool = True

    @property
    def edge(self) -> float:
        return self.probability - self.usual


@dataclass
class Choice:
    view: View
    action: Action
    strategy: StrategyName
    checks: list[Check] = field(default_factory=list)
    # Part of the portfolio to buy.
    share: float = 0.0


@dataclass(frozen=True)
class Limits:
    """Shares of the portfolio that the platform allows."""

    position: float
    asset_class: float


def _review_holding(view: View, strategy: StrategyName, settings: Settings) -> Choice:
    # In a nervous market, a prediction below the usual one is enough to sell.
    level = 0.0 if strategy == "protect" else -settings.margin
    checks = [Check(name="weak", value=view.edge, level=level, passed=view.edge <= level)]
    if not view.is_trading:
        checks.append(Check(name="open", passed=False))
    sells = all(check.passed for check in checks)
    return Choice(view, "sell" if sells else "hold", strategy, checks)


def _review_purchase(view: View, strategy: StrategyName, settings: Settings) -> Choice:
    checks = [
        Check(
            name="strong",
            value=view.edge,
            level=settings.margin,
            passed=view.edge >= settings.margin,
        )
    ]
    if strategy == "protect":
        checks.append(Check(name="calm", passed=False))
    elif strategy == "follow":
        checks.append(
            Check(name="above_average", value=view.distance, level=0, passed=view.distance > 0)
        )
    else:
        checks.append(
            Check(name="oversold", value=view.rsi, level=OVERSOLD, passed=view.rsi < OVERSOLD)
        )
    checks.append(Check(name="usual_day", passed=not view.was_unusual))
    if view.articles >= MIN_ARTICLES:
        checks.append(
            Check(name="news", value=view.tone, level=BAD_TONE, passed=view.tone > BAD_TONE)
        )
    if view.just_sold:
        checks.append(Check(name="patience", passed=False))
    if not view.is_trading:
        checks.append(Check(name="open", passed=False))
    buys = all(check.passed for check in checks)
    return Choice(view, "buy" if buys else "hold", strategy, checks)


def plan(
    regime: Regime,
    views: Sequence[View],
    held: dict[int, float],
    classes: dict[int, str],
    settings: Settings,
    limits: Limits,
) -> list[Choice]:
    """One choice per asset: sales first, then purchases, the most promising first.

    `held`: share of the portfolio in each asset, and `classes` their class.
    """
    strategy = STRATEGIES[regime]
    choices = [
        _review_holding(view, strategy, settings)
        if view.asset_id in held
        else _review_purchase(view, strategy, settings)
        for view in views
    ]
    order: dict[Action, int] = {"sell": 0, "buy": 1, "hold": 2}
    choices.sort(key=lambda item: (order[item.action], -item.view.edge, item.view.asset_id))
    kept = {
        asset: share
        for asset, share in held.items()
        if not any(item.action == "sell" and item.view.asset_id == asset for item in choices)
    }
    by_class: dict[str, float] = {}
    for asset, share in kept.items():
        by_class[classes[asset]] = by_class.get(classes[asset], 0.0) + share
    invested = sum(kept.values())
    share = min(settings.position_share, limits.position) * SIZE[strategy]
    for item in choices:
        if item.action != "buy":
            continue
        name = item.view.asset_class
        room = min(settings.max_invested - invested, limits.asset_class - by_class.get(name, 0.0))
        # Shares are sums of floating point numbers: 0.6 - 0.5 is slightly under 0.1.
        fits = share <= room + 1e-9
        item.checks.append(Check(name="room", value=max(room, 0.0), level=share, passed=fits))
        if not fits:
            item.action = "hold"
            continue
        item.share = share
        invested += share
        by_class[name] = by_class.get(name, 0.0) + share
    return choices
