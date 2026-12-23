from collections.abc import Callable
from uuid import uuid4

from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.modules.market.models import LatestQuote
from tests.market.fake_sources import FakeSources

SignUp = Callable[..., dict[str, str]]
URL = "/api/v1/portfolios"


def test_portfolio_needs_an_open_market(client: TestClient, sign_up: SignUp) -> None:
    user = sign_up("sami")
    assert client.get(URL, headers=user).json() == []
    assert client.post(URL, json={"name": "Main"}, headers=user).status_code == 409


def test_create_and_rename(client: TestClient, sign_up: SignUp, market: FakeSources) -> None:
    user = sign_up("sami")
    created = client.post(URL, json={"name": " Main "}, headers=user).json()
    assert (created["name"], created["cash"], created["total_return"]) == ("Main", 100_000, 0)
    url = f"{URL}/{created['id']}"
    assert client.patch(url, json={"name": "Long term"}, headers=user).status_code == 204
    assert client.patch(url, json={"name": " "}, headers=user).status_code == 422
    assert client.get(URL, headers=user).json()[0]["name"] == "Long term"


def test_number_of_portfolios_is_limited(
    client: TestClient, sign_up: SignUp, market: FakeSources
) -> None:
    user = sign_up("sami")
    answers = [client.post(URL, json={"name": str(n)}, headers=user) for n in range(11)]
    assert [a.status_code for a in answers] == [201] * 10 + [409]


def test_portfolios_are_private(client: TestClient, sign_up: SignUp, market: FakeSources) -> None:
    owner, other = sign_up("sami"), sign_up("lina", "administrator")
    created = client.post(URL, json={"name": "Main"}, headers=owner).json()
    url = f"{URL}/{created['id']}"
    for path in ("", "/performance", "/risk", "/orders", "/transactions"):
        assert client.get(url + path, headers=owner).status_code == 200
        assert client.get(url + path, headers=other).status_code == 404
    assert client.post(f"{url}/reset", headers=other).status_code == 404
    assert client.get(URL, headers=other).json() == []


def test_two_users_keep_different_dashboards(client: TestClient, sign_up: SignUp) -> None:
    first, second = sign_up("sami"), sign_up("lina")
    url = "/api/v1/users/me/dashboard"
    assert client.get(url, headers=first).json() is None
    client.put(url, json={"panels": ["risk", "value"]}, headers=first)
    client.put(url, json={"panels": ["news"]}, headers=second)
    assert client.get(url, headers=first).json() == {"panels": ["risk", "value"]}
    assert client.get(url, headers=second).json() == {"panels": ["news"]}
    assert client.put(url, json={"panels": ["<b>"]}, headers=first).status_code == 422


def test_a_deposit_is_not_a_gain(
    client: TestClient, session: Session, sign_up: SignUp, market: FakeSources
) -> None:
    session.execute(update(LatestQuote).values(is_trading=True))
    session.commit()
    user = sign_up("sami")
    url = f"{URL}/{client.post(URL, json={'name': 'Main'}, headers=user).json()['id']}"
    order = {"symbol": "AAPL", "side": "buy", "quantity": "5", "idempotency_key": str(uuid4())}
    client.post(f"{url}/orders", json=order, headers=user)
    before = client.get(url, headers=user).json()
    past = client.get(f"{url}/performance", headers=user).json()
    assert client.post(f"{url}/deposits", json={"amount": 5000}, headers=user).status_code == 204
    after = client.get(url, headers=user).json()
    assert after["cash"] == before["cash"] + 5000
    assert (after["total_pnl"], after["day_pnl"]) == (before["total_pnl"], before["day_pnl"])
    values = client.get(f"{url}/performance", headers=user).json()
    assert [point["value"] - 5000 for point in values] == [point["value"] for point in past]
    kinds = [
        event["kind"] for event in client.get("/api/v1/activity", headers=user).json()["events"]
    ]
    assert sorted(kinds) == ["deposit", "opened", "trade"]
    # The capital has a maximum, and the portfolios of other users stay closed.
    assert client.post(f"{url}/deposits", json={"amount": 10**6}, headers=user).status_code == 422
    assert client.post(f"{url}/deposits", json={"amount": -5}, headers=user).status_code == 422
    other = sign_up("leila")
    assert client.post(f"{url}/deposits", json={"amount": 5}, headers=other).status_code == 404
