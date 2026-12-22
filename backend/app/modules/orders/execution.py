"""How an order becomes a trade. No database here, so each rule is easy to test."""

from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from app.modules.portfolio.valuation import AssetPrice, money

PRICE_STEP = Decimal("0.000001")


@dataclass(frozen=True)
class Costs:
    """Shares of the price or of the amount."""

    commission: Decimal
    half_spread: Decimal
    slippage: Decimal


@dataclass(frozen=True)
class Fill:
    quantity: Decimal
    price: Decimal
    accrued_interest: Decimal
    amount: Decimal
    fees: Decimal


def execution_price(last: Decimal, side: str, order_type: str, costs: Costs) -> Decimal:
    """Buyers pay more than the last price, sellers receive less.

    A limit order waits for its price, so it has no slippage.
    """
    gap = costs.half_spread + (Decimal(0) if order_type == "limit" else costs.slippage)
    factor = 1 + gap if side == "buy" else 1 - gap
    return (last * factor).quantize(PRICE_STEP, ROUND_HALF_UP)


def limit_is_reached(limit: Decimal, side: str, last: Decimal, costs: Costs) -> bool:
    price = execution_price(last, side, "limit", costs)
    return price <= limit if side == "buy" else price >= limit


def make_fill(quantity: Decimal, price: Decimal, market: AssetPrice, costs: Costs) -> Fill:
    accrued = money(quantity * market.accrued)
    traded = money(quantity * price)
    return Fill(
        quantity=quantity,
        price=price,
        accrued_interest=accrued,
        amount=traded + accrued,
        fees=money(traded * costs.commission),
    )


def released_cost(cost_basis: Decimal, held: Decimal, sold: Decimal) -> Decimal:
    """Part of the cost that leaves with the quantity sold. A full sale takes all of it."""
    return cost_basis if sold == held else money(cost_basis * sold / held)


def triggered_protection(
    last: Decimal, stop_loss: Decimal | None, take_profit: Decimal | None
) -> tuple[str, Decimal] | None:
    if stop_loss is not None and last <= stop_loss:
        return "stop_loss", stop_loss
    if take_profit is not None and last >= take_profit:
        return "take_profit", take_profit
    return None
