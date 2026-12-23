from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from tests.orders.conftest import Desk

URL = "/api/v1/activity"


def test_activity_lists_real_events_and_counts_the_new_ones(
    client: TestClient,
    session: Session,
    desk: Desk,
) -> None:
    # Inside one test transaction, now() never moves: the account is made older.
    session.execute(text("UPDATE users SET notifications_seen_at = now() - interval '1 hour'"))
    session.expire_all()
    desk.order("buy", "10")
    desk.order("sell", "50")
    activity = client.get(URL, headers=desk.headers).json()
    kinds = {event["kind"]: event for event in activity["events"]}
    assert set(kinds) == {"opened", "trade", "refused"}
    assert activity["unread"] == 3
    assert kinds["trade"]["symbol"] == "AAPL"
    assert kinds["trade"]["quantity"] == 10
    assert "cannot sell more" in kinds["refused"]["reasons"][0]
    assert client.post(f"{URL}/seen", headers=desk.headers).status_code == 204
    after = client.get(URL, headers=desk.headers).json()
    assert after["unread"] == 0
    assert len(after["events"]) == 3
    assert not any(event["is_new"] for event in after["events"])


def test_activity_is_private(
    client: TestClient,
    desk: Desk,
    sign_up,
) -> None:
    portfolio = int(desk.url.rsplit("/", 1)[1])
    other = client.get(URL, params={"portfolio_id": portfolio}, headers=sign_up("eve")).json()
    assert other == {"unread": 0, "events": []}
