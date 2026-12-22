from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.modules.market.models import Asset, LatestQuote, MarketClock
from app.modules.orders.models import Order
from app.modules.parameters.models import SystemParameter

SignUp = Callable[..., dict[str, str]]


class Client:
    def __init__(self, client: TestClient, headers: dict[str, str]) -> None:
        self.client, self.headers = client, headers
        created = client.post("/api/v1/portfolios", json={"name": "Main"}, headers=headers)
        self.portfolio = f"/api/v1/portfolios/{created.json()['id']}"
        self.url = f"{self.portfolio}/recommendations"

    def call(self, method: str, path: str = "", status: int = 200, **body: Any) -> Any:
        answer = self.client.request(method, self.url + path, json=body, headers=self.headers)
        assert answer.status_code == status, answer.text
        return answer.json()


@pytest.fixture
def owner(client: TestClient, sign_up: SignUp) -> Client:
    return Client(client, sign_up("sami"))


@pytest.fixture(autouse=True)
def every_market_is_open(session: Session) -> None:
    session.execute(update(LatestQuote).values(is_trading=True))
    session.commit()


def check_limits(item: Any) -> None:
    weights = [line["target"] for line in item["lines"]]
    assert item["measures"]["after"]["cash"] + sum(weights) == pytest.approx(1)
    assert min(weights) >= 0 and max(weights) <= 0.25
    classes: dict[str, float] = {}
    for line in item["lines"]:
        classes[line["asset_class"]] = classes.get(line["asset_class"], 0) + line["target"]
    assert max(classes.values()) <= 0.6


def test_a_recommendation_changes_nothing_before_it_is_accepted(owner: Client) -> None:
    item = owner.call("POST", status=201, profile="balanced")
    check_limits(item)
    assert item["uses_model"] and item["status"] == "proposed" and not item["is_outdated"]
    assert item["measures"]["before"]["cash"] == 1
    # Bonds have no prediction and serve to spread the risk.
    assert {line["probability"] is None for line in item["lines"]} == {True, False}
    before = owner.client.get(owner.portfolio, headers=owner.headers).json()
    assert before["open_positions"] == []

    done = owner.call("POST", f"/{item['id']}/accept")
    assert done["status"] == "accepted"
    assert {order["status"] for order in done["results"]} == {"filled"}
    after = owner.client.get(owner.portfolio, headers=owner.headers).json()
    shares = {p["symbol"]: p["value"] / after["total_value"] for p in after["open_positions"]}
    for line in item["lines"]:
        assert shares[line["symbol"]] == pytest.approx(line["target"], abs=0.003)
    # The risk announced is the one that the risk page then measures.
    risk = owner.client.get(f"{owner.portfolio}/risk", headers=owner.headers).json()
    announced = item["measures"]["after"]["value_at_risk"]
    assert risk["value_at_risk_share"] == pytest.approx(announced, rel=0.03)
    owner.call("POST", f"/{item['id']}/accept", status=409)


def test_a_second_recommendation_sells_too(owner: Client) -> None:
    first = owner.call("POST", status=201, profile="bold")
    owner.call("POST", f"/{first['id']}/accept")
    second = owner.call("POST", status=201, profile="cautious")
    check_limits(second)
    assert second["measures"]["after"]["cash"] > second["measures"]["before"]["cash"] + 0.3
    done = owner.call("POST", f"/{second['id']}/accept")
    sides = [order["side"] for order in done["results"]]
    assert "sell" in sides and sides == sorted(sides, reverse=True)
    assert {order["status"] for order in done["results"]} == {"filled"}
    assert [item["id"] for item in owner.call("GET")] == [second["id"], first["id"]]


def test_the_risk_check_can_refuse(owner: Client, session: Session) -> None:
    item = owner.call("POST", status=201)
    session.execute(
        update(SystemParameter)
        .where(SystemParameter.key == "risk.max_position_share")
        .values(value="0.01")
    )
    session.commit()
    done = owner.call("POST", f"/{item['id']}/accept")
    assert "rejected" in {order["status"] for order in done["results"]}
    refused = next(order for order in done["results"] if order["status"] == "rejected")
    assert "limit" in refused["reasons"][0]


def test_closed_markets_and_old_prices(owner: Client, session: Session) -> None:
    item = owner.call("POST", status=201)
    symbol = next(line["symbol"] for line in item["lines"] if line["trade"] > 0)
    asset_id = session.scalar(select(Asset.id).where(Asset.symbol == symbol))
    session.execute(
        update(LatestQuote).where(LatestQuote.asset_id == asset_id).values(is_trading=False)
    )
    session.commit()
    done = owner.call("POST", f"/{item['id']}/accept")
    assert [o["symbol"] for o in done["results"] if o["status"] == "closed"] == [symbol]

    other = owner.call("POST", status=201)
    owner.call("POST", f"/{other['id']}/dismiss")
    owner.call("POST", f"/{other['id']}/accept", status=409)
    old = owner.call("POST", status=201)
    count = len(session.scalars(select(Order.id)).all())
    clock = session.scalars(select(MarketClock)).one()
    clock.market_date = clock.market_date.replace(year=clock.market_date.year + 1)
    session.commit()
    owner.call("POST", f"/{old['id']}/accept", status=409)
    assert len(session.scalars(select(Order.id)).all()) == count


def test_recommendations_are_private(owner: Client, client: TestClient, sign_up: SignUp) -> None:
    item = owner.call("POST", status=201)
    other = Client(client, sign_up("leila"))
    other.call("POST", f"/{item['id']}/accept", status=404)
    assert client.get(owner.url, headers=other.headers).status_code == 404
    agent = client.post("/api/v1/agent", json={}, headers=other.headers).json()["agent"]
    url = f"/api/v1/portfolios/{agent['portfolio_id']}/recommendations"
    assert client.post(url, json={}, headers=other.headers).status_code == 409
