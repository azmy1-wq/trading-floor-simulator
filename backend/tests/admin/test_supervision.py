from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.actuarial import importer, risk_data
from app.modules.audit.models import AuditLog
from app.modules.backtests.models import BacktestResult
from app.modules.market.models import MarketClock
from app.modules.users.models import User
from tests.actuarial.test_api import PROFILE
from tests.orders.conftest import Desk

API = "/api/v1"
URL = f"{API}/admin/supervision"
SignUp = Callable[..., dict[str, str]]


@pytest.fixture
def boss(sign_up: SignUp) -> dict[str, str]:
    return sign_up("boss", role="administrator")


def test_the_overview_counts_what_happened(
    client: TestClient, session: Session, sign_up: SignUp, boss: dict[str, str]
) -> None:
    def read() -> Any:
        answer = client.get(URL, headers=boss)
        assert answer.status_code == 200, answer.text
        return answer.json()

    def used(overview: Any) -> dict[str, int]:
        return {item["name"]: item["this_week"] for item in overview["activities"]}

    before = read()
    desk = Desk(client, session, sign_up("sami"))
    desk.set_price("AAPL", "100")
    assert desk.order("buy", "10")["status"] == "filled"
    assert desk.order("buy", "900")["status"] == "rejected"
    after = read()
    assert after["users"]["total"] == before["users"]["total"] + 1
    assert after["users"]["seen_this_week"] == before["users"]["seen_this_week"] + 1
    assert used(after)["orders"] == used(before)["orders"] + 1
    assert used(after)["refused_orders"] == used(before)["refused_orders"] + 1
    assert len(after["days"]) == 14
    # Both days are read, in case midnight passes during the test.
    assert sum(day["orders"] for day in after["days"][-2:]) >= 2

    platform = after["platform"]
    assert platform["database_bytes"] > 0
    # Nothing is downloaded in the tests.
    assert 0 < platform["simulated_assets"] <= platform["assets"]
    assert platform["models"] and all(item["version"] >= 1 for item in platform["models"])


def test_performance_adds_up_personal_portfolios(
    client: TestClient, session: Session, sign_up: SignUp, boss: dict[str, str]
) -> None:
    def rows(**params: Any) -> list[Any]:
        answer = client.get(f"{URL}/performance", params=params, headers=boss)
        assert answer.status_code == 200, answer.text
        assert answer.json()["total"] >= len(answer.json()["items"])
        return list(answer.json()["items"])

    desk = Desk(client, session, sign_up("ali"))
    desk.set_price("AAPL", "100")
    desk.order("buy", "100")
    desk.set_price("AAPL", "200")
    second = client.post(f"{API}/portfolios", json={"name": "Second"}, headers=desk.headers)
    assert second.status_code == 201
    challenge = client.get(f"{API}/challenges", headers=desk.headers).json()[0]
    joined = client.post(f"{API}/challenges/{challenge['id']}/join", headers=desk.headers)
    assert joined.status_code == 201

    ali = rows(search="ALI")[0]
    values = [desk.get()["total_value"], 100_000]
    assert ali["total_value"] == pytest.approx(sum(values))
    assert ali["total_return"] == pytest.approx(sum(values) / 200_000 - 1)
    assert [item["purpose"] for item in ali["portfolios"]] == ["personal", "personal", "challenge"]
    assert (ali["orders"], ali["refused_orders"]) == (1, 0)
    # An administrator never sees who hides behind a username.
    assert "email" not in ali and "full_name" not in ali

    everyone = rows(sort="return")
    assert everyone[0]["username"] == "ali"
    # The administrator has no portfolio, and comes after those who have one.
    assert everyone[-1]["total_return"] is None
    names = [row["username"] for row in rows(sort="name")]
    assert names == sorted(names)
    assert [row["username"] for row in rows(sort="name", offset=1, limit=1)] == names[1:2]
    assert rows(search="%") == []


def test_saved_simulations_are_listed_and_deleted(
    client: TestClient,
    session: Session,
    sign_up: SignUp,
    boss: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail() -> None:
        raise OSError("no network")

    monkeypatch.setattr(risk_data, "fetch", fail)
    importer.run(session, {})
    user = sign_up("sami")

    def post(path: str, **body: Any) -> Any:
        answer = client.post(f"{API}{path}", json=body, headers=user)
        assert answer.status_code in (200, 201), answer.text
        return answer.json()

    def results(**params: Any) -> Any:
        answer = client.get(f"{URL}/results", params=params, headers=boss)
        assert answer.status_code == 200, answer.text
        return answer.json()

    today: date = session.get_one(MarketClock, 1).market_date
    test = post(
        "/backtests",
        symbol="AAPL",
        start=(today - timedelta(days=180)).isoformat(),
        end=(today - timedelta(days=1)).isoformat(),
        initial_cash="10000",
        strategies=[{"type": "buy_and_hold"}, {"type": "rsi_reversion"}],
    )
    overview = client.get(f"{API}/stress", headers=user).json()
    post(
        "/stress/tests",
        bank_ids=[bank["id"] for bank in overview["banks"]],
        scenario_ids=[overview["scenarios"][0]["id"]],
    )
    model = post("/actuarial/models", name="Drivers", variables=["driver_age"])
    product = post("/actuarial/products", name="Basic", model_id=model["id"])
    quote = post("/actuarial/quotes", product_id=product["id"], profile=PROFILE)
    assert quote["id"]
    scenario = client.get(f"{API}/scenarios", headers=user).json()[0]
    run = post(f"/scenarios/{scenario['id']}/runs")
    # A game in progress is not a result yet.
    assert {item["kind"] for item in results()["items"]} == {"strategy", "stress", "quote"}
    for week in range(1, 9):
        client.put(
            f"{API}/scenarios/runs/{run['id']}/weeks/{week}",
            json={"shares": 0.2, "bonds": 0.3, "gold": 0.1},
            headers=user,
        )
    portfolio = post("/portfolios", name="Main")
    post(f"/portfolios/{portfolio['id']}/recommendations", profile="balanced")

    page = results(search="sam")
    assert page["total"] == 5
    assert {item["username"] for item in page["items"]} == {"sami"}
    assert all(item["title"] and item["summary"] and item["details"] for item in page["items"])
    assert results(search="nobody") == {"total": 0, "items": []}
    parts = [results(offset=step, limit=1)["items"][0] for step in range(5)]
    assert parts == page["items"]
    assert [item["id"] for item in results(kind="strategy")["items"]] == [test["id"]]

    def delete(item: Any, headers: dict[str, str]) -> int:
        path = f"{URL}/results/{item['kind']}/{item['id']}"
        return client.delete(path, headers=headers).status_code

    kept = [item for item in page["items"] if item["kind"] == "recommendation"]
    assert [delete(item, boss) for item in kept] == [409]
    for item in page["items"]:
        if item in kept:
            continue
        assert delete(item, user) == 403
        assert delete(item, boss) == 204
        assert delete(item, boss) == 404
    assert results()["total"] == 1
    assert session.scalars(select(BacktestResult)).all() == []
    entry = session.scalars(select(AuditLog).where(AuditLog.action == "result.deleted")).first()
    boss_id = session.scalar(select(User.id).where(User.username == "boss"))
    assert entry and entry.user_id == boss_id
    assert entry.before_data and entry.before_data["owner"] == "sami"
