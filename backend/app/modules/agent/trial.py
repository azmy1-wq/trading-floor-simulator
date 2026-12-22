"""Plays the agent on past prices, with the same rules and the same costs as in the simulation.

The predictions of each period come from a model that had learned only from the days
before it. Decisions use the close of a day, and trades the opening of the next one.
"""

import math
from bisect import bisect_left
from dataclasses import dataclass
from datetime import date

from app.modules.agent.policy import Limits, plan
from app.modules.agent.schemas import Regime, Settings
from app.modules.agent.signals import Book
from app.modules.backtests.engine import QUANTITY_STEPS, Run
from app.modules.backtests.schemas import Costs, Trade

# Calendar days without buying again an asset that was just sold.
PATIENCE = 7


@dataclass
class Holding:
    quantity: float
    paid: float
    stop: float


class Account:
    def __init__(self, cash: float, costs: Costs) -> None:
        self.cash, self.costs = cash, costs
        self.gap = costs.half_spread + costs.slippage
        self.holdings: dict[int, Holding] = {}
        self.run = Run()

    def buy(self, day: date, asset: int, price: float, budget: float, stop_loss: float) -> None:
        paid_price = price * (1 + self.gap)
        budget = min(budget, self.cash)
        affordable = budget / (paid_price * (1 + self.costs.commission))
        quantity = math.floor(affordable * QUANTITY_STEPS) / QUANTITY_STEPS
        if quantity <= 0:
            return
        fees = quantity * paid_price * self.costs.commission
        paid = quantity * paid_price + fees
        self.cash -= paid
        self.holdings[asset] = Holding(quantity, paid, paid_price * (1 - stop_loss))
        self._record(day, "buy", quantity, paid_price, fees, None)

    def sell(self, day: date, asset: int, price: float) -> None:
        holding = self.holdings.pop(asset)
        sold_price = price * (1 - self.gap)
        fees = holding.quantity * sold_price * self.costs.commission
        received = holding.quantity * sold_price - fees
        self.cash += received
        self._record(day, "sell", holding.quantity, sold_price, fees, received - holding.paid)

    def _record(
        self, day: date, side: str, quantity: float, price: float, fees: float, profit: float | None
    ) -> None:
        self.run.trades.append(
            Trade.model_validate(
                {
                    "date": day,
                    "side": side,
                    "quantity": quantity,
                    "price": price,
                    "fees": fees,
                    "profit": profit,
                }
            )
        )


class Tape:
    """The bar of each asset on each day, and the last known close."""

    def __init__(self, book: Book) -> None:
        self.book = book
        self.last: dict[int, float] = {}

    def bar(self, asset: int, day: date) -> tuple[float, float, float] | None:
        """Open, low and close."""
        history = self.book.assets[asset]
        index = bisect_left(history.days, day)
        if index == len(history.days) or history.days[index] != day:
            return None
        return float(history.open[index]), float(history.low[index]), float(history.close[index])


def test_days(book: Book) -> range:
    """Positions in the calendar: from the day after the first prediction."""
    first = min((day for _, day in book.chances), default=None)
    if first is None:
        return range(0)
    return range(bisect_left(book.calendar, first) + 1, len(book.calendar))


def play(
    book: Book, settings: Settings, limits: Limits, cash: float, costs: Costs
) -> tuple[Run, dict[Regime, int]]:
    account, tape = Account(cash, costs), Tape(book)
    classes = {asset: history.asset_class for asset, history in book.assets.items()}
    regimes: dict[Regime, int] = {"rising": 0, "falling": 0, "nervous": 0}
    sold: dict[int, date] = {}
    for position in test_days(book):
        day, before = book.calendar[position], book.calendar[position - 1]
        regime = book.regime(position - 1)
        regimes[regime] += 1
        bars = {asset: tape.bar(asset, day) for asset in book.assets}
        opening = {
            asset: bar[0] if (bar := bars[asset]) else tape.last.get(asset, 0.0) for asset in bars
        }
        values = {a: h.quantity * opening[a] for a, h in account.holdings.items()}
        total = account.cash + sum(values.values())
        views = []
        for asset in book.assets:
            just_sold = asset in sold and (day - sold[asset]).days < PATIENCE
            view = book.view(asset, before, just_sold=just_sold, is_trading=bars[asset] is not None)
            if view is not None:
                views.append(view)
        held = {asset: value / total for asset, value in values.items()}
        for choice in plan(regime, views, held, classes, settings, limits):
            asset = choice.view.asset_id
            if choice.action == "sell":
                account.sell(day, asset, opening[asset])
                sold[asset] = day
            elif choice.action == "buy":
                budget = choice.share * total
                account.buy(day, asset, opening[asset], budget, settings.stop_loss)
        for asset, bar in bars.items():
            if bar is None:
                continue
            holding = account.holdings.get(asset)
            if holding is not None and bar[1] <= holding.stop:
                # A price that opens lower than the stop is sold at the opening.
                account.sell(day, asset, min(bar[0], holding.stop))
                sold[asset] = day
            tape.last[asset] = bar[2]
        invested = sum(h.quantity * tape.last[a] for a, h in account.holdings.items())
        account.run.values.append(account.cash + invested)
        account.run.days_invested += invested / (account.cash + invested)
    return account.run, regimes


def keep(book: Book, assets: list[int], cash: float, costs: Costs) -> Run:
    """Buy equal parts on the first day, or later for an asset without a price, then wait."""
    account, tape = Account(cash, costs), Tape(book)
    waiting = set(assets)
    part = cash / len(assets)
    for position in test_days(book):
        day = book.calendar[position]
        for asset in assets:
            bar = tape.bar(asset, day)
            if bar is None:
                continue
            if asset in waiting:
                account.buy(day, asset, bar[0], part, 1.0)
                waiting.remove(asset)
            tape.last[asset] = bar[2]
        invested = sum(h.quantity * tape.last[a] for a, h in account.holdings.items())
        account.run.values.append(account.cash + invested)
        account.run.days_invested += invested / (account.cash + invested)
    return account.run
