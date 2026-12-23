from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import func, select, text
from sqlalchemy.exc import DBAPIError

from app.modules.market import replay
from app.modules.market.models import Asset, BondDetails, MarketClock
from app.modules.orders import service as orders
from app.modules.portfolio.models import CashMovement, Portfolio, Position
from tests.orders.conftest import Desk


def ledger_total(desk: Desk) -> float:
    return float(desk.session.scalar(select(func.sum(CashMovement.amount))) or 0)


def check_books(desk: Desk) -> None:
    """Ledger total = cash, and value = starting cash + all profits."""
    data = desk.get()
    assert ledger_total(desk) == pytest.approx(data["cash"], abs=1e-6)
    profits = data["realised_pnl"] + data["unrealised_pnl"]
    assert data["total_pnl"] == pytest.approx(profits, abs=1e-6)


def test_worked_example(desk: Desk) -> None:
    """Three trades, calculated by hand. Costs: 0.1% on the price, 0.1% commission."""
    assert desk.order("buy", "10")["status"] == "filled"  # 10 x 100.10 = 1001.00 + 1.00
    desk.set_price("AAPL", "110")
    desk.order("buy", "10")  # 10 x 110.11 = 1101.10 + 1.10
    desk.set_price("AAPL", "120")
    desk.order("sell", "5")  # 5 x 119.88 = 599.40 - 0.60

    data = desk.get()
    (position,) = data["open_positions"]
    # Cost 1002.00 + 1102.20 = 2104.20 for 20 shares: 105.21 each.
    assert (position["quantity"], position["average_cost"]) == (15, 105.21)
    assert data["cash"] == 100_000 - 1002.00 - 1102.20 + 598.80
    assert data["realised_pnl"] == pytest.approx(598.80 - 5 * 105.21)  # 72.75
    assert data["unrealised_pnl"] == pytest.approx(15 * (120 - 105.21))  # 221.85
    assert data["total_value"] == pytest.approx(data["cash"] + 1800)
    check_books(desk)


def test_a_full_sale_closes_the_position(desk: Desk) -> None:
    desk.order("buy", "3")
    desk.order("sell", "1")
    desk.order("sell", "2")
    data = desk.get()
    assert data["open_positions"] == []
    (closed,) = data["closed_positions"]
    assert closed["closed_at"] and closed["realised_pnl"] == pytest.approx(data["total_pnl"])
    check_books(desk)
    desk.order("buy", "1")
    assert len(desk.get()["open_positions"]) == 1


@pytest.mark.parametrize("symbol", ["MSFT", "BOND2036", "GOLD", "EURUSD"])
def test_each_asset_class_can_be_bought_and_sold(desk: Desk, symbol: str) -> None:
    # The costs of two euros would round to nothing.
    quantity = "200" if symbol == "EURUSD" else "2"
    for side in ("buy", "sell"):
        assert desk.order(side, quantity, symbol)["status"] == "filled"
    assert desk.get()["total_value"] < 100_000  # the costs
    check_books(desk)


def test_prices_sent_by_the_browser_are_ignored(desk: Desk) -> None:
    desk.order("buy", "1", price=0.01)
    assert desk.get("/transactions")["items"][0]["price"] == 100.1


def test_the_same_order_sent_twice_counts_once(desk: Desk) -> None:
    key = str(uuid4())
    first, second = (desk.order("buy", "1", idempotency_key=key) for _ in range(2))
    assert first["id"] == second["id"]
    assert desk.get()["open_positions"][0]["quantity"] == 1


def test_orders_beyond_the_limits_are_refused_with_the_reason(desk: Desk) -> None:
    order = desk.order("buy", "300")  # 30% of the portfolio, limit 25%
    assert (order["status"], order["decision"]) == ("rejected", "reject")
    # 30,000 of the 99,940 left after the costs.
    assert "AAPL would be 30.02% of the portfolio. The limit is 25.00%." in order["reasons"]
    assert "Not enough cash" in desk.order("buy", "1000")["reasons"][0]
    assert "cannot sell more" in desk.order("sell", "1")["reasons"][0]
    assert desk.get()["cash"] == 100_000
    near = desk.order("buy", "220")
    assert (near["status"], near["decision"]) == ("filled", "warn")


def test_class_and_value_at_risk_limits(desk: Desk) -> None:
    for symbol in ("MSFT", "NVDA", "JPM"):
        desk.set_price(symbol, "100")
    assert desk.order("buy", "240")["status"] == "filled"
    assert desk.order("buy", "240", "MSFT")["status"] == "filled"
    refused = desk.order("buy", "200", "NVDA")
    assert any("class “Shares” would be 68" in reason for reason in refused["reasons"])

    portfolio = desk.session.scalars(select(Portfolio)).one()
    portfolio.max_daily_var_share = Decimal("0.001")
    desk.session.commit()
    refused = desk.order("buy", "10", "JPM")
    assert any("Value at Risk" in reason for reason in refused["reasons"])


def test_preview_changes_nothing_and_announces_the_result(desk: Desk) -> None:
    body = {"symbol": "AAPL", "side": "buy", "quantity": "10"}
    url = f"{desk.url}/orders/preview"
    preview = desk.client.post(url, json=body, headers=desk.headers).json()
    assert (preview["price"], preview["amount"], preview["fees"]) == (100.1, 1001, 1)
    assert preview["decision"] == "accept" and preview["var_share"] > 0
    assert desk.get()["cash"] == 100_000
    desk.order("buy", "10")
    assert desk.get()["cash"] == preview["cash_after"]


def test_a_limit_order_waits_for_its_price(desk: Desk) -> None:
    order = desk.order("buy", "10", order_type="limit", limit_price="95")
    assert order["status"] == "pending"
    desk.step()
    assert desk.get("/orders")[0]["status"] == "pending"
    desk.set_price("AAPL", "94")
    desk.step()
    assert desk.get("/orders")[0]["status"] == "filled"
    assert desk.get("/transactions")["items"][0]["price"] == pytest.approx(94.047)
    check_books(desk)


def test_a_waiting_order_can_be_cancelled_once(desk: Desk) -> None:
    order = desk.order("buy", "10", order_type="limit", limit_price="95")
    url = f"{desk.url}/orders/{order['id']}/cancel"
    assert desk.client.post(url, headers=desk.headers).status_code == 204
    assert desk.client.post(url, headers=desk.headers).status_code == 409
    desk.set_price("AAPL", "90")
    desk.step()
    assert desk.get()["open_positions"] == []


@pytest.mark.parametrize(
    ("price", "order_type", "sign"), [("89", "stop_loss", -1), ("121", "take_profit", 1)]
)
def test_protections_sell_the_position(desk: Desk, price: str, order_type: str, sign: int) -> None:
    desk.order("buy", "10")
    position = desk.get()["open_positions"][0]
    url = f"{desk.url}/positions/{position['id']}/protection"

    def protect(stop_loss: str, take_profit: str) -> int:
        body = {"stop_loss": stop_loss, "take_profit": take_profit}
        return desk.client.put(url, json=body, headers=desk.headers).status_code

    assert protect("101", "120") == 422
    assert protect("90", "99") == 422
    assert protect("90", "120") == 204
    desk.step()
    assert len(desk.get()["open_positions"]) == 1
    desk.set_price("AAPL", price)
    desk.step()
    data = desk.get()
    assert data["open_positions"] == []
    assert data["realised_pnl"] * sign > 0
    order = desk.get("/orders")[0]
    assert (order["order_type"], order["origin"], order["status"]) == (
        order_type,
        "system",
        "filled",
    )
    check_books(desk)


def test_a_bond_pays_its_coupons(desk: Desk) -> None:
    desk.order("buy", "100", "BOND2036")
    bond = desk.session.scalars(
        select(BondDetails).join(Asset).where(Asset.symbol == "BOND2036")
    ).one()
    clock = desk.session.get_one(MarketClock, 1)
    portfolio = desk.session.scalars(select(Portfolio)).one()
    data = desk.get()
    (held,) = data["open_positions"]
    assert held["accrued_interest"] > 0
    assert held["value"] == pytest.approx(100 * held["price"] + held["accrued_interest"], abs=0.01)
    cash = data["cash"]
    clock.market_date += timedelta(days=183)
    desk.session.commit()
    desk.step()
    desk.step()  # the same day again: no second payment
    assert desk.get()["cash"] - cash == pytest.approx(100 * float(bond.coupon_rate) * 100 / 2)
    desk.session.refresh(portfolio)
    assert portfolio.valued_on == desk.session.get_one(MarketClock, 1).market_date
    check_books(desk)


def test_history_filters(desk: Desk) -> None:
    desk.order("buy", "5")
    desk.order("sell", "2")
    desk.order("buy", "1", "GOLD")
    assert desk.get("/transactions")["total"] == 3
    assert desk.get("/transactions", symbol="aapl")["total"] == 2
    assert desk.get("/transactions", side="sell")["total"] == 1
    clock = desk.session.get_one(MarketClock, 1)
    day = clock.market_date.isoformat()
    assert desk.get("/transactions", start=day, end=day)["total"] == 3
    before = (clock.market_date - timedelta(days=1)).isoformat()
    assert desk.get("/transactions", end=before)["total"] == 0


def test_daily_values_follow_the_market(desk: Desk) -> None:
    desk.order("buy", "10")
    desk.step()
    desk.set_price("AAPL", "130")
    desk.step()
    (point,) = desk.get("/performance")
    assert point["value"] == desk.get()["total_value"]
    assert point["benchmark"] == 100_000
    clock = desk.session.get_one(MarketClock, 1)
    clock.market_date += timedelta(days=1)
    desk.session.commit()
    desk.set_price("AAPL", "120")
    assert desk.get()["day_pnl"] == -100
    desk.step()
    assert len(desk.get("/performance")) == 2
    # An administrator restarts the market: the recorded days would be in the future.
    replay.restart(desk.session)
    desk.step()
    assert len(desk.get("/performance")) == 1


def test_risk_report(desk: Desk) -> None:
    empty = desk.get("/risk")
    assert empty["value_at_risk"] is None and empty["by_currency"][0]["share"] == 1
    desk.order("buy", "100")
    one = desk.get("/risk")
    assert one["herfindahl"] == 1 and one["correlation"] is None
    desk.set_price("EURUSD", "1")
    desk.order("buy", "10000", "EURUSD")
    desk.order("buy", "20", "BOND2036")
    risk = desk.get("/risk")
    assert risk["history_days"] == 250
    assert 0 < risk["value_at_risk"] < risk["expected_shortfall"]
    # Two similar holdings and a small one.
    assert 2 < risk["equivalent_holdings"] < 3
    shares = {item["name"]: item["share"] for item in risk["by_currency"]}
    assert shares["EUR"] == pytest.approx(0.1, abs=0.001)
    assert sum(shares.values()) == pytest.approx(1)
    assert 7 < risk["bond_duration"] < 9
    assert risk["correlation"]["values"][0][0] == pytest.approx(1)


def test_reset_archives_the_portfolio(desk: Desk) -> None:
    desk.order("buy", "10")
    desk.order("buy", "10", order_type="limit", limit_price="50")
    answer = desk.client.post(f"{desk.url}/reset", headers=desk.headers).json()
    assert (answer["cash"], answer["open_positions"], answer["name"]) == (100_000, [], "Main")
    assert desk.client.get(desk.url, headers=desk.headers).status_code == 404
    assert len(desk.client.get("/api/v1/portfolios", headers=desk.headers).json()) == 1
    # The old trades are still stored.
    assert desk.session.scalar(select(func.count()).select_from(Position)) == 1


def test_a_hidden_asset_can_only_be_sold(desk: Desk) -> None:
    desk.order("buy", "10")
    desk.session.scalars(select(Asset).where(Asset.symbol == "AAPL")).one().is_active = False
    desk.session.commit()
    body = {"symbol": "AAPL", "side": "buy", "quantity": "1", "idempotency_key": str(uuid4())}
    answer = desk.client.post(f"{desk.url}/orders", json=body, headers=desk.headers)
    assert answer.status_code == 404
    assert desk.order("sell", "10")["status"] == "filled"


def test_the_ledger_cannot_be_rewritten(desk: Desk) -> None:
    desk.order("buy", "10")
    for table in ("cash_movements", "transactions"):
        with pytest.raises(DBAPIError, match="append-only"), desk.session.begin_nested():
            desk.session.execute(text(f"DELETE FROM {table}"))  # noqa: S608


def test_one_broken_portfolio_does_not_stop_the_others(
    desk: Desk, monkeypatch: pytest.MonkeyPatch
) -> None:
    desk.client.post("/api/v1/portfolios", json={"name": "Second"}, headers=desk.headers)
    original, calls = orders._record_value, []

    def fail_first(*args: object) -> None:
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("broken")
        original(*args)  # type: ignore[arg-type]

    monkeypatch.setattr(orders, "_record_value", fail_first)
    desk.step()
    assert len(calls) == 2
