"""Plays a strategy on past prices. No database here.

The decision is taken at the close of a day and carried out at the opening of
the next one, with the same costs as a real order. All the cash is invested, or
none. What is still held at the end is valued at the last close, not sold.
"""

import math
from dataclasses import dataclass, field
from datetime import date

import numpy as np
from numpy.typing import NDArray

from app.modules.backtests.schemas import Costs, Metrics, Strategy, Trade
from app.modules.backtests.strategies import decide
from app.modules.risk import metrics as risk

Array = NDArray[np.float64]

# Quantities have four decimals, as in orders.
QUANTITY_STEPS = 10_000


@dataclass(frozen=True)
class Prices:
    """Every known day in order, including the days before the test."""

    dates: list[date]
    open: Array
    close: Array


@dataclass
class Run:
    values: list[float] = field(default_factory=list)
    trades: list[Trade] = field(default_factory=list)
    # Sum of the shares invested each day: 1 for a day fully invested.
    days_invested: float = 0


def simulate(
    strategy: Strategy, prices: Prices, first: int, initial_cash: float, costs: Costs
) -> Run:
    """`first` is the position of the first day of the test. It needs an earlier day."""
    hold = decide(strategy, prices.close, first - 1)
    gap = costs.half_spread + costs.slippage
    run = Run()
    cash, quantity, paid = initial_cash, 0.0, 0.0
    for day in range(first, len(prices.dates)):
        wanted = bool(hold[day - 1])
        if wanted and quantity == 0:
            price = float(prices.open[day]) * (1 + gap)
            affordable = cash / (price * (1 + costs.commission))
            quantity = math.floor(affordable * QUANTITY_STEPS) / QUANTITY_STEPS
            if quantity > 0:
                fees = quantity * price * costs.commission
                paid = quantity * price + fees
                cash -= paid
                run.trades.append(_trade(prices.dates[day], "buy", quantity, price, fees, None))
        elif not wanted and quantity > 0:
            price = float(prices.open[day]) * (1 - gap)
            fees = quantity * price * costs.commission
            received = quantity * price - fees
            cash += received
            profit = received - paid
            run.trades.append(_trade(prices.dates[day], "sell", quantity, price, fees, profit))
            quantity = 0.0
        run.days_invested += quantity > 0
        run.values.append(cash + quantity * float(prices.close[day]))
    return run


def _trade(
    day: date, side: str, quantity: float, price: float, fees: float, profit: float | None
) -> Trade:
    return Trade.model_validate(
        {
            "date": day,
            "side": side,
            "quantity": quantity,
            "price": round(price, 6),
            "fees": round(fees, 2),
            "profit": None if profit is None else round(profit, 2),
        }
    )


def measure(run: Run, initial_cash: float, risk_free_rate: float) -> Metrics:
    history = np.array([initial_cash, *run.values])
    returns = history[1:] / history[:-1] - 1
    growth = float(history[-1]) / initial_cash
    sales = [trade.profit for trade in run.trades if trade.profit is not None]
    return Metrics(
        final_value=round(run.values[-1], 2),
        total_return=growth - 1,
        annual_return=growth ** (risk.TRADING_DAYS / len(returns)) - 1,
        volatility=risk.annual_volatility(returns),
        sharpe_ratio=risk.sharpe_ratio(returns, risk_free_rate),
        max_drawdown=risk.max_drawdown(history),
        trades=len(run.trades),
        winning_sales=sum(profit > 0 for profit in sales),
        sales=len(sales),
        fees=round(sum(trade.fees for trade in run.trades), 2),
        time_invested=run.days_invested / len(run.values),
    )
