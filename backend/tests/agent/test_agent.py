from collections.abc import Callable
from datetime import date
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.modules.agent import service
from app.modules.agent.models import Agent, AgentDecision
from app.modules.market import replay
from app.modules.market.models import Asset, PriceBar
from app.modules.ml import service as ml
from app.modules.ml.models import ModelVersion
from app.modules.orders import service as orders
from app.modules.orders.models import Order, Transaction
from app.modules.parameters.models import SystemParameter
from app.modules.portfolio.models import Portfolio, Position
from app.modules.predictions.models import Prediction, TrialPrediction

URL = "/api/v1/agent"
# Buys as soon as the prediction is not below the usual one.
EAGER = {"margin": 0, "position_share": 0.05, "max_invested": 0.9, "stop_loss": 0.08}
SignUp = Callable[..., dict[str, str]]


@pytest.fixture
def user(sign_up: SignUp) -> dict[str, str]:
    return sign_up("sami")


@pytest.fixture
def rising(session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    """A calm rising market, where every asset is above its average and looks good."""
    monkeypatch.setattr("app.modules.agent.signals.read_regime", lambda *_: "rising")
    session.execute(update(Prediction).values(probability=0.9))
    session.commit()
    load = service.signals.load

    def load_high(current: Session) -> Any:
        book = load(current)
        if book is not None:
            for history in book.assets.values():
                history.distance[:] = 0.1
            book.unusual.clear()
        return book

    monkeypatch.setattr(service.signals, "load", load_high)


def start(client: TestClient, user: dict[str, str], **settings: float) -> Any:
    answer = client.post(URL, json={**EAGER, **settings}, headers=user)
    assert answer.status_code == 201, answer.text
    return answer.json()["agent"]


def next_day(session: Session) -> None:
    """Move the market to the opening of the next day."""
    clock = replay.get_clock(session)
    assert clock is not None
    clock.step = replay.STEPS - 1
    session.commit()
    assert replay.advance(session)


def decisions(client: TestClient, user: dict[str, str], **params: Any) -> Any:
    answer = client.get(f"{URL}/decisions", params=params, headers=user)
    assert answer.status_code == 200, answer.text
    return answer.json()


@pytest.mark.usefixtures("rising")
def test_the_agent_trades_and_explains_itself(
    client: TestClient, session: Session, user: dict[str, str]
) -> None:
    agent = start(client, user)
    assert (agent["status"], agent["last_day"]) == ("running", None)
    service.run_all(session)
    everything = decisions(client, user, limit=100)
    assets = session.scalar(
        select(func.count()).select_from(Asset).where(Asset.asset_class != "bond")
    )
    assert everything["total"] == assets
    bought = decisions(client, user, action="buy", limit=100)["items"]
    assert bought
    assert {item["order_status"] for item in bought} == {"filled"}

    detail = client.get(f"{URL}/decisions/{bought[0]['id']}", headers=user).json()
    assert all(check["passed"] for check in detail["checks"])
    assert detail["order"]["risk_decision"] in ("accept", "warn")
    assert detail["order"]["fees"] > 0
    assert len(detail["steps"]) == 15
    for item in everything["items"]:
        # Every decision says why, purchases or not.
        rows = client.get(f"{URL}/decisions/{item['id']}", headers=user).json()["checks"]
        assert rows and all(row["passed"] for row in rows) == (item["action"] != "hold")

    # Everything went through the usual orders, with the agent as their origin.
    assert set(session.scalars(select(Order.origin))) == {"agent"}
    positions = session.scalars(select(Position)).unique().all()
    assert len(positions) == len(bought)
    for position in positions:
        price = session.scalars(
            select(Transaction.price).where(Transaction.position_id == position.id)
        ).one()
        assert position.stop_loss is not None
        assert 0.9 < position.stop_loss / price < 0.93

    # One decision per asset and per day.
    service.run_all(session)
    assert decisions(client, user)["total"] == assets


@pytest.mark.usefixtures("rising")
def test_the_agent_cannot_bypass_the_risk_check(
    client: TestClient, session: Session, user: dict[str, str]
) -> None:
    start(client, user)
    session.execute(
        update(SystemParameter)
        .where(SystemParameter.key == "risk.max_daily_var_share")
        .values(value="0.0001")
    )
    session.commit()
    service.run_all(session)
    refused = decisions(client, user, action="buy")["items"]
    assert refused and {item["order_status"] for item in refused} == {"rejected"}
    detail = client.get(f"{URL}/decisions/{refused[0]['id']}", headers=user).json()
    assert detail["order"]["risk_decision"] == "reject"
    assert "Value at Risk" in detail["order"]["risk_reasons"][-1]
    assert session.scalar(select(func.count()).select_from(Transaction)) == 0
    portfolio = session.scalars(select(Portfolio)).one()
    assert portfolio.cash_balance == portfolio.initial_cash


@pytest.mark.usefixtures("rising")
def test_the_stop_button(client: TestClient, session: Session, user: dict[str, str]) -> None:
    start(client, user)
    assert client.post(f"{URL}/stop", headers=user).json()["agent"]["status"] == "stopped"
    service.run_all(session)
    assert decisions(client, user)["total"] == 0
    assert client.post(f"{URL}/start", headers=user).json()["agent"]["status"] == "running"
    service.run_all(session)
    count = decisions(client, user)["total"]
    assert count > 0
    client.post(f"{URL}/stop", headers=user)
    next_day(session)
    service.run_all(session)
    assert decisions(client, user)["total"] == count


@pytest.mark.usefixtures("rising")
def test_weak_predictions_are_sold_and_judged(
    client: TestClient, session: Session, user: dict[str, str]
) -> None:
    start(client, user)
    service.run_all(session)
    bought = decisions(client, user, action="buy", limit=100)["items"]
    session.execute(update(Prediction).values(probability=0.1))
    session.commit()
    next_day(session)
    service.run_all(session)
    sold = decisions(client, user, action="sell", limit=100)["items"]
    assert {item["symbol"] for item in sold} == {item["symbol"] for item in bought}
    page = client.get(URL, headers=user).json()["agent"]
    # The results are still in the future.
    assert page["record"]["buy"] is None
    for _ in range(5):
        next_day(session)
    page = client.get(URL, headers=user).json()["agent"]
    record = page["record"]
    assert record["buy"]["count"] == len(bought)
    assert 0 <= record["sell"]["right_share"] <= 1
    item = decisions(client, user, action="buy", limit=100)["items"][0]
    asset_id = session.scalar(select(Asset.id).where(Asset.symbol == item["symbol"]))
    bars = session.scalars(
        select(PriceBar)
        .where(PriceBar.asset_id == asset_id, PriceBar.bar_date >= date.fromisoformat(item["day"]))
        .order_by(PriceBar.bar_date)
        .limit(5)
    ).all()
    assert item["result"] == pytest.approx(float(bars[4].close / bars[0].open - 1))


@pytest.mark.usefixtures("rising")
def test_the_user_rates_only_their_own_agent(
    client: TestClient, session: Session, user: dict[str, str], sign_up: SignUp
) -> None:
    start(client, user)
    service.run_all(session)
    decision = decisions(client, user, action="buy")["items"][0]["id"]
    url = f"{URL}/decisions/{decision}/rating"
    assert client.put(url, json={"rating": 4}, headers=user).status_code == 204
    assert client.put(url, json={"rating": 6}, headers=user).status_code == 422
    record = client.get(URL, headers=user).json()["agent"]["record"]
    assert (record["ratings"], record["average_rating"]) == (1, 4)
    other = sign_up("leila")
    assert client.put(url, json={"rating": 1}, headers=other).status_code == 404
    start(client, other)
    assert client.put(url, json={"rating": 1}, headers=other).status_code == 404
    assert client.get(f"{URL}/decisions/{decision}", headers=other).status_code == 404
    assert client.post(URL, json=EAGER, headers=other).status_code == 409


@pytest.mark.usefixtures("rising")
def test_the_user_can_sell_but_not_buy_in_its_portfolio(
    client: TestClient, session: Session, user: dict[str, str]
) -> None:
    portfolio = f"/api/v1/portfolios/{start(client, user)['portfolio_id']}"
    service.run_all(session)
    held = client.get(portfolio, headers=user).json()["open_positions"][0]
    body = {
        "symbol": held["symbol"],
        "quantity": str(held["quantity"]),
        "idempotency_key": "7b0c2f0e-9a53-4a52-8f7b-0d1f4f5b8c11",
    }
    buy = client.post(f"{portfolio}/orders", json={**body, "side": "buy"}, headers=user)
    assert buy.status_code == 409
    sale = client.post(f"{portfolio}/orders", json={**body, "side": "sell"}, headers=user)
    assert sale.json()["status"] == "filled"
    assert client.post(f"{portfolio}/reset", headers=user).status_code == 409

    again = client.post(f"{URL}/restart", headers=user).json()["agent"]
    assert again["settings"] == pytest.approx(EAGER)
    fresh = client.get(f"/api/v1/portfolios/{again['portfolio_id']}", headers=user).json()
    assert (fresh["cash"], fresh["open_positions"]) == (100_000, [])
    assert decisions(client, user)["total"] == 0
    assert client.get(portfolio, headers=user).status_code == 404


@pytest.mark.usefixtures("rising")
def test_a_market_that_goes_back_erases_later_decisions(
    client: TestClient, session: Session, user: dict[str, str]
) -> None:
    start(client, user)
    service.run_all(session)
    first = replay.get_clock(session)
    assert first is not None
    day = first.market_date
    next_day(session)
    service.run_all(session)
    replay.restart(session)
    orders.process_market(session)
    service.run_all(session)
    assert set(session.scalars(select(AgentDecision.day))) == {day}


def test_one_broken_agent_does_not_stop_the_others(
    client: TestClient, session: Session, user: dict[str, str], sign_up: SignUp
) -> None:
    broken, healthy = start(client, user), start(client, sign_up("leila"))
    session.execute(update(Agent).where(Agent.id == broken["id"]).values(settings={"margin": "?"}))
    session.commit()
    service.run_all(session)
    session.expire_all()
    assert session.get_one(Agent, broken["id"]).last_day is None
    assert session.get_one(Agent, healthy["id"]).last_day is not None


def test_trial_predictions_never_know_the_result(session: Session, user: dict[str, str]) -> None:
    version = ml.registry.active_version(session, ml.registry.TREND)
    assert version is not None and version.trained_until is not None
    last = session.scalar(select(func.max(TrialPrediction.as_of)))
    assert last is not None and last < version.trained_until
    # Versions trained before the agent existed are completed by the worker.
    session.query(TrialPrediction).delete()
    ml.update(session, {})
    assert session.scalar(select(func.max(TrialPrediction.as_of))) == last
    assert ml.registry.active_version(session, ml.registry.TREND) is version


def test_settings_are_tried_on_past_prices(client: TestClient, user: dict[str, str]) -> None:
    answer = client.post(f"{URL}/test", json=EAGER, headers=user)
    assert answer.status_code == 200, answer.text
    result = answer.json()
    assert [curve["name"] for curve in result["curves"]] == ["agent", "equal_parts", "market"]
    assert {len(curve["values"]) for curve in result["curves"]} == {len(result["dates"])}
    assert sum(result["regimes"].values()) == len(result["dates"])
    today = client.get("/api/v1/market", headers=user).json()["clock"]["market_time"][:10]
    assert result["dates"][-1] < today
    agent = result["curves"][0]["metrics"]
    assert agent["trades"] > 0 and agent["fees"] > 0
    assert client.post(f"{URL}/test", json=EAGER, headers=user).json() == result
    wrong = client.post(f"{URL}/test", json={**EAGER, "max_invested": 2}, headers=user)
    assert wrong.status_code == 422


def test_the_agent_waits_for_its_model(
    client: TestClient, session: Session, sign_up: SignUp
) -> None:
    session.execute(update(ModelVersion).values(status="archived"))
    session.commit()
    headers = sign_up("sami")
    start(client, headers)
    service.run_all(session)
    page = client.get(URL, headers=headers).json()
    assert page["model"] is None and page["agent"]["last_day"] is None
    assert page["market"]["regime"] in ("rising", "falling", "nervous")
    assert client.post(f"{URL}/test", json=EAGER, headers=headers).status_code == 409


def test_quantities_leave_room_for_costs(session: Session) -> None:
    prices = service.load_prices(session, replay.get_clock(session).market_date)  # type: ignore[union-attr]
    price = next(iter(prices.values()))
    quantity = service._quantity(session, price, Decimal(1000))
    costs = orders.get_costs(session)
    unit = price.price * (1 + costs.half_spread + costs.slippage) + price.accrued
    paid = quantity * unit
    # At most one step of quantity is missing.
    assert 0 <= 1000 - paid * (1 + costs.commission) < 2 * price.price * Decimal("0.0001")
