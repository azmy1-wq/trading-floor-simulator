from decimal import Decimal as D

from app.modules.orders.execution import (
    Costs,
    execution_price,
    limit_is_reached,
    make_fill,
    released_cost,
    triggered_protection,
)
from app.modules.portfolio.valuation import AssetPrice

COSTS = Costs(commission=D("0.001"), half_spread=D("0.0005"), slippage=D("0.0005"))


def quote(price: str, accrued: str = "0") -> AssetPrice:
    return AssetPrice(1, "TEST", "stock", D(price), D(accrued), True, True)


def test_price_includes_spread_slippage_and_commission() -> None:
    assert execution_price(D(100), "buy", "market", COSTS) == D("100.1")
    assert execution_price(D(100), "sell", "market", COSTS) == D("99.9")
    fill = make_fill(D(10), D("100.1"), quote("100"), COSTS)
    assert (fill.amount, fill.fees) == (D("1001.00"), D("1.00"))


def test_a_limit_order_never_trades_at_a_worse_price() -> None:
    # The last price is under the limit, but the buyer's price is not.
    assert not limit_is_reached(D(100), "buy", D("99.99"), COSTS)
    assert limit_is_reached(D(100), "buy", D("99.95"), COSTS)
    assert execution_price(D("99.95"), "buy", "limit", COSTS) <= D(100)
    assert not limit_is_reached(D(100), "sell", D("100.01"), COSTS)
    assert limit_is_reached(D(100), "sell", D("100.06"), COSTS)


def test_bond_buyers_pay_the_accrued_interest() -> None:
    fill = make_fill(D(10), D("98"), quote("98", "1.25"), COSTS)
    assert (fill.accrued_interest, fill.amount) == (D("12.50"), D("992.50"))
    assert fill.fees == D("0.98")  # no commission on the interest


def test_a_full_sale_releases_the_whole_cost() -> None:
    assert released_cost(D("100.01"), D(3), D(1)) == D("33.34")
    assert released_cost(D("66.67"), D(2), D(2)) == D("66.67")


def test_protection_triggers_at_its_price() -> None:
    assert triggered_protection(D(90), D(90), None) == ("stop_loss", D(90))
    assert triggered_protection(D(111), D(90), D(110)) == ("take_profit", D(110))
    assert triggered_protection(D(100), D(90), D(110)) is None
