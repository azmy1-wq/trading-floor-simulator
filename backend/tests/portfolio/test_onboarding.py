from collections.abc import Callable
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.modules.market import importer, replay
from tests.market.fake_sources import FakeSources
from tests.orders.conftest import Desk

SignUp = Callable[..., dict[str, str]]
API = "/api/v1"
ANSWERS = {
    "full_name": "Sami Ben Ali",
    "experience_level": "intermediate",
    "interests": ["stocks", "bonds"],
    "starting_capital": "25000",
}


def test_onboarding_saves_the_answers_and_opens_a_portfolio(
    client: TestClient,
    desk: Desk,
    sign_up: SignUp,
) -> None:
    headers = sign_up("nour")
    assert client.get(f"{API}/users/me", headers=headers).json()["is_onboarded"] is False
    limits = client.get(f"{API}/onboarding", headers=headers).json()
    assert limits == {"smallest": 1000, "largest": 1_000_000, "default": 100_000}
    for refused in ("10", "5000000"):
        body = {**ANSWERS, "starting_capital": refused}
        assert client.post(f"{API}/onboarding", json=body, headers=headers).status_code == 422
    profile = client.post(f"{API}/onboarding", json=ANSWERS, headers=headers).json()
    assert profile["is_onboarded"] is True
    assert profile["interests"] == ["stocks", "bonds"]
    assert profile["experience_level"] == "intermediate"
    [portfolio] = client.get(f"{API}/portfolios", headers=headers).json()
    assert portfolio["total_value"] == 25_000
    assert client.post(f"{API}/onboarding", json=ANSWERS, headers=headers).status_code == 409
    # A reset gives back the chosen capital, not the platform's amount.
    reset = client.post(f"{API}/portfolios/{portfolio['id']}/reset", headers=headers).json()
    assert reset["initial_cash"] == 25_000


def test_onboarding_before_the_market_opens_keeps_the_capital(
    client: TestClient, session: Session, sources: FakeSources, sign_up: SignUp
) -> None:
    headers = sign_up("nour")
    assert client.post(f"{API}/onboarding", json=ANSWERS, headers=headers).status_code == 200
    assert client.get(f"{API}/portfolios", headers=headers).json() == []
    sources.online = False
    importer.run(session, {})
    created = client.post(f"{API}/portfolios", json={"name": "Main"}, headers=headers).json()
    assert created["initial_cash"] == 25_000


def test_the_intraday_curve_ends_on_the_value_of_the_portfolio(
    desk: Desk,
    session: Session,
) -> None:
    replay.publish(session)
    session.commit()
    desk.order("buy", "10")
    desk.order("buy", "20", "BOND2030")
    clock = replay.get_clock(session)
    assert clock is not None
    for _ in range(replay.STEPS + 3):
        replay.advance(session)
        desk.step()
    desk.order("sell", "4")
    curve = desk.get("/intraday")
    assert len(curve) == replay.STEPS + 1
    assert Decimal(str(curve[-1]["value"])) == Decimal(str(desk.get()["total_value"]))
    assert len({point["time"][:10] for point in curve}) == 2
    # After a restart the ledger is in the future: no curve rather than a wrong one.
    replay.restart(session)
    assert desk.get("/intraday") == []


def test_visitors_and_users_see_the_same_session(
    client: TestClient,
    desk: Desk,
    session: Session,
) -> None:
    replay.publish(session)
    session.commit()
    ticks = client.get(f"{API}/market/assets/AAPL/intraday", headers=desk.headers).json()
    public = client.get(f"{API}/public/market").json()
    price = next(q["price"] for q in public["quotes"] if q["symbol"] == "AAPL")
    assert ticks[-1]["price"] == price
    assert len(client.get(f"{API}/public/market/AAPL/bars", params={"days": 31}).json()) > 10
    assert client.get(f"{API}/public/market/NOPE/bars").status_code == 404
