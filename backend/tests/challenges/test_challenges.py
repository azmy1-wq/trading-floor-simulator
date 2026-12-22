from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.modules.challenges import service
from app.modules.challenges.models import Challenge, Participant
from app.modules.portfolio.models import Portfolio

URL = "/api/v1/challenges"
ADMIN = "/api/v1/admin/challenges"
SignUp = Callable[..., dict[str, str]]


def body(start: float, end: float) -> dict[str, Any]:
    now = datetime.now(UTC)
    return {
        "title": "Race",
        "description": "Best return wins.",
        "starts_at": (now + timedelta(hours=start)).isoformat(),
        "ends_at": (now + timedelta(hours=end)).isoformat(),
    }


def test_ties_share_a_rank() -> None:
    assert service.rank([0.05, 0.1, 0.05, -0.2]) == [2, 1, 2, 4]
    assert service.rank([0.100001, 0.1]) == [1, 1]
    assert service.rank([]) == []


def test_a_challenge_from_start_to_end(
    client: TestClient, session: Session, sign_up: SignUp
) -> None:
    challenge = client.get(URL, headers=sign_up("zoe")).json()[0]
    url = f"{URL}/{challenge['id']}"
    users = {name: sign_up(name) for name in ("ali", "bea", "carl")}
    for headers in users.values():
        assert client.post(f"{url}/join", headers=headers).status_code == 201
    assert client.post(f"{url}/join", headers=users["ali"]).status_code == 409
    portfolios = {
        name: client.get(url, headers=headers).json()["portfolio_id"]
        for name, headers in users.items()
    }
    # Nobody can start again after a bad beginning.
    reset = client.post(f"/api/v1/portfolios/{portfolios['ali']}/reset", headers=users["ali"])
    assert reset.status_code == 409

    # The ledger is the only way to change cash, so the results are set directly here.
    for name, cash in (("ali", 90_000), ("bea", 110_000), ("carl", 110_000)):
        session.execute(
            update(Portfolio)
            .where(Portfolio.id == portfolios[name])
            .values(cash_balance=Decimal(cash))
        )
    session.commit()
    expected = [("bea", 1, 0.1), ("carl", 1, 0.1), ("ali", 3, -0.1)]

    def ranking() -> list[tuple[str, int, float]]:
        lines = client.get(url, headers=users["ali"]).json()["ranking"]
        assert [line["username"] for line in lines if line["is_me"]] == ["ali"]
        return [(line["username"], line["rank"], line["total_return"]) for line in lines]

    assert ranking() == [(name, rank, pytest.approx(value)) for name, rank, value in expected]
    service.close_finished(session)
    assert session.get_one(Challenge, challenge["id"]).closed_at is None

    session.execute(
        update(Challenge).values(
            ends_at=datetime.now(UTC) - timedelta(seconds=1),
            starts_at=datetime.now(UTC) - timedelta(days=1),
        )
    )
    session.commit()
    service.close_finished(session)
    assert ranking() == [(name, rank, pytest.approx(value)) for name, rank, value in expected]
    final = client.get(url, headers=users["ali"]).json()
    assert (final["status"], final["portfolio_id"]) == ("finished", None)
    path = f"/api/v1/portfolios/{portfolios['ali']}"
    assert client.get(path, headers=users["ali"]).status_code == 404
    assert client.post(f"{url}/join", headers=sign_up("late")).status_code == 409
    assert len(session.scalars(select(Participant)).all()) == 3


def test_an_administrator_organises_a_challenge(client: TestClient, sign_up: SignUp) -> None:
    admin, user = sign_up("boss", "administrator"), sign_up("sami")
    assert client.post(ADMIN, json=body(1, 0.5), headers=admin).status_code == 422
    assert client.post(ADMIN, json=body(-2, -1), headers=admin).status_code == 422
    created = client.post(ADMIN, json=body(1, 2), headers=admin).json()
    assert created["status"] == "upcoming"
    url = f"{URL}/{created['id']}"
    assert client.post(f"{url}/join", headers=user).status_code == 409
    change = f"{ADMIN}/{created['id']}"
    assert client.put(change, json=body(-1, 2), headers=admin).json()["status"] == "running"
    assert client.post(f"{url}/join", headers=user).status_code == 201
    # An earlier end closes it.
    assert client.put(change, json=body(-1, -0.1), headers=admin).json()["status"] == "finished"
    assert client.put(change, json=body(-1, 2), headers=admin).status_code == 409
