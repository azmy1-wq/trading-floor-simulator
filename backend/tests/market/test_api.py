from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session
from starlette.websockets import WebSocketDisconnect

from app.modules.jobs import service as jobs
from app.modules.market import importer, live, replay, service
from tests.market.fake_sources import FakeSources

SignUp = Callable[..., dict[str, str]]
API = "/api/v1"


def symbols(client: TestClient, headers: dict[str, str]) -> set[str]:
    answer = client.get(f"{API}/market", headers=headers).json()
    return {quote["symbol"] for quote in answer["quotes"]}


def test_market_is_empty_before_the_first_import(client: TestClient, sign_up: SignUp) -> None:
    user = sign_up("sami")
    assert client.get(f"{API}/market", headers=user).json() == {"clock": None, "quotes": []}
    assert client.get(f"{API}/market/economy", headers=user).json() == []
    assert client.get(f"{API}/market/assets/AAPL", headers=user).status_code == 404


def test_market_details_and_bonds(client: TestClient, sign_up: SignUp, market: FakeSources) -> None:
    user = sign_up("sami")
    assert len(symbols(client, user)) == 21
    share = client.get(f"{API}/market/assets/aapl", headers=user).json()
    assert share["quote"]["source"] == "yahoo" and share["bond"] is None
    bond = client.get(f"{API}/market/assets/BOND2036", headers=user).json()
    # 4% coupon and a flat 4% curve.
    assert bond["quote"]["price"] == pytest.approx(100, abs=0.05)
    assert 5 < bond["bond"]["modified_duration"] < 10


def test_disabled_asset_disappears_for_users(
    client: TestClient, sign_up: SignUp, market: FakeSources
) -> None:
    user, admin = sign_up("sami"), sign_up("boss", "administrator")
    assets = client.get(f"{API}/admin/data", headers=admin).json()["assets"]
    ids = {asset["symbol"]: asset["id"] for asset in assets}
    url = f"{API}/admin/data/assets/{ids['AAPL']}"
    assert client.patch(url, json={"is_active": False}, headers=admin).status_code == 204
    assert "AAPL" not in symbols(client, user)
    assert client.get(f"{API}/market/assets/AAPL/bars", headers=user).status_code == 404
    assert client.patch(url, json={"is_active": True}, headers=admin).status_code == 204
    assert "AAPL" in symbols(client, user)
    spy = f"{API}/admin/data/assets/{ids['SPY']}"
    assert client.patch(spy, json={"is_active": False}, headers=admin).status_code == 409
    entry = client.get(f"{API}/audit", headers=admin).json()[0]
    assert entry["action"] == "asset.updated"
    assert entry["after_data"] == {"asset": "AAPL", "active": True}


def test_import_is_queued_once_then_runs(
    client: TestClient, session: Session, sign_up: SignUp, sources: FakeSources
) -> None:
    admin = sign_up("boss", "administrator")
    url = f"{API}/admin/data/import"
    assert client.post(url, headers=admin).status_code == 202
    assert client.post(url, headers=admin).status_code == 409
    assert jobs.run_next(session, {importer.JOB_TYPE: importer.run})
    status = client.get(f"{API}/admin/data", headers=admin).json()
    assert status["jobs"][0]["status"] == "done"
    assert status["clock"]["status"] == "running"


def test_replay_commands(client: TestClient, sign_up: SignUp, market: FakeSources) -> None:
    admin = sign_up("boss", "administrator")
    for action, status in (("pause", "paused"), ("resume", "running"), ("restart", "running")):
        answer = client.post(f"{API}/admin/data/replay", json={"action": action}, headers=admin)
        assert answer.status_code == 204
        clock = client.get(f"{API}/market", headers=admin).json()["clock"]
        assert clock["status"] == status


def test_live_quotes_need_a_valid_token(
    client: TestClient,
    session: Session,
    sign_up: SignUp,
    market: FakeSources,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The live channel opens its own connection, which cannot see this test's data.
    monkeypatch.setattr(
        live, "read_message", lambda: service.read_market(session).model_dump_json()
    )
    monkeypatch.setattr(live, "_is_allowed", lambda token: token == "valid")
    with client.websocket_connect(f"{API}/market/live") as socket:
        socket.send_text("valid")
        assert len(socket.receive_json()["quotes"]) == 21
    with client.websocket_connect(f"{API}/market/live") as socket:
        socket.send_text("wrong")
        with pytest.raises(WebSocketDisconnect) as refusal:
            socket.receive_text()
        assert refusal.value.code == live.NOT_SIGNED_IN


def test_the_order_book_surrounds_the_price(
    client: TestClient, session: Session, sign_up: SignUp, market: FakeSources
) -> None:
    user = sign_up("sami")
    for _ in range(3):
        replay.advance(session)
    for symbol in ("AAPL", "EURUSD"):
        price = client.get(f"/api/v1/market/assets/{symbol}", headers=user).json()["quote"]["price"]
        url = f"/api/v1/market/assets/{symbol}/book"
        book = client.get(url, headers=user).json()
        bids = [level["price"] for level in book["bids"]]
        asks = [level["price"] for level in book["asks"]]
        # No price appears twice, and the best prices come first.
        assert bids == sorted(set(bids), reverse=True) and asks == sorted(set(asks))
        assert len(bids) == len(asks) == 10
        assert bids[0] < price < asks[0] or book["spread"] > 0
        assert client.get(url, headers=user).json() == book
        times = [trade["time"] for trade in book["trades"]]
        assert times and times == sorted(times, reverse=True)
