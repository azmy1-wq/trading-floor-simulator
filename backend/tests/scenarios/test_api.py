from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.modules.market import replay
from app.modules.market.models import PriceBar

URL = "/api/v1/scenarios"
ADMIN = "/api/v1/admin/scenarios"
SAFE = {"shares": 0.2, "bonds": 0.3, "gold": 0.1}
SignUp = Callable[..., dict[str, str]]


def decide(client: TestClient, run: Any, headers: dict[str, str], week: int, split: Any) -> Any:
    return client.put(f"{URL}/runs/{run['id']}/weeks/{week}", json=split, headers=headers)


def test_the_future_stays_hidden(client: TestClient, sign_up: SignUp) -> None:
    user, other = sign_up("sami"), sign_up("leila")
    scenario = client.get(URL, headers=user).json()[0]
    run = client.post(f"{URL}/{scenario['id']}/runs", headers=user).json()
    assert (run["weeks"], run["outcome"], len(run["values"])) == ([], None, 1)
    assert run["total_weeks"] == 8
    after = decide(client, run, user, 1, SAFE).json()
    assert len(after["weeks"]) == 1 and after["weeks"][0]["headline"]
    # A double click, a jump ahead, someone else, and more than all the money.
    assert decide(client, run, user, 1, SAFE).status_code == 409
    assert decide(client, run, user, 3, SAFE).status_code == 409
    assert decide(client, run, other, 2, SAFE).status_code == 404
    assert client.get(f"{URL}/runs/{run['id']}", headers=other).status_code == 404
    assert decide(client, run, user, 2, {**SAFE, "gold": 0.6}).status_code == 422
    # Starting again continues the same game.
    assert client.post(f"{URL}/{scenario['id']}/runs", headers=user).json() == after

    for week in range(2, 9):
        after = decide(client, run, user, week, SAFE).json()
    outcome = after["outcome"]
    assert outcome["result"] == pytest.approx(
        after["values"][-1] / after["values"][0] - 1, abs=1e-6
    )
    assert outcome["passed"] and outcome["costs"] > 0
    listed = client.get(URL, headers=user).json()[0]
    assert (listed["plays"], listed["passed"], listed["open_run_id"]) == (1, True, None)


def test_real_periods_end_before_the_replay(
    client: TestClient, session: Session, sign_up: SignUp
) -> None:
    user = sign_up("sami")
    results = {}
    for scenario in client.get(URL, headers=user).json():
        if scenario["kind"] != "historical":
            continue
        run = client.post(f"{URL}/{scenario['id']}/runs", headers=user).json()
        assert run["first_day"] is None
        for week in range(1, 9):
            run = decide(client, run, user, week, {"shares": 1, "bonds": 0, "gold": 0}).json()
        first = replay.first_day(session)
        assert first is not None and run["last_day"] < first.isoformat()
        results[scenario["name"]] = run["outcome"]["shares_only"]
    fall, rise = results["A real period: A"], results["A real period: B"]
    assert fall < 0 < rise


def test_invented_prices_are_never_called_real(
    client: TestClient, session: Session, sign_up: SignUp
) -> None:
    user = sign_up("sami")

    def play_real_period() -> tuple[bool, bool]:
        listed = client.get(URL, headers=user).json()
        scenario = next(item for item in listed if item["kind"] == "historical")
        run = client.post(f"{URL}/{scenario['id']}/runs", headers=user).json()
        return scenario["is_invented"], run["is_invented"]

    session.execute(update(PriceBar).values(source="simulated"))
    assert play_real_period() == (True, True)
    # The real prices arrive. The game already started keeps the invented ones.
    session.execute(update(PriceBar).values(source="yahoo"))
    assert play_real_period() == (False, True)


def test_an_administrator_writes_a_scenario(client: TestClient, sign_up: SignUp) -> None:
    user, admin = sign_up("sami"), sign_up("boss", "administrator")
    week = {"shares": -0.02, "bonds": 0.01, "gold": 0, "headline": "News"}
    body = {"name": "Mine", "description": "Text", "is_published": True, "weeks": [week] * 4}
    created = client.post(ADMIN, json=body, headers=admin)
    assert created.status_code == 201, created.text
    run = client.post(f"{URL}/{created.json()['id']}/runs", headers=user).json()
    # A change does not touch a game in progress.
    changed = {**body, "weeks": [{**week, "shares": 0.5}] * 5, "is_published": False}
    url = f"{ADMIN}/{created.json()['id']}"
    assert client.put(url, json=changed, headers=admin).json()["is_published"] is False
    assert decide(client, run, user, 1, SAFE).json()["weeks"] == [week]
    assert run["total_weeks"] == 4
    assert "Mine" not in {item["name"] for item in client.get(URL, headers=user).json()}
    assert client.put(url, json={**body, "weeks": None}, headers=admin).status_code == 422
