from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient

from tests.orders.conftest import Desk

SignUp = Callable[..., dict[str, str]]
API = "/api/v1"
URL = f"{API}/guide"


def onboard(client: TestClient, headers: dict[str, str], level: str, **answers: str) -> None:
    body = {
        "full_name": "Nour Ben Ali",
        "experience_level": level,
        "starting_capital": "1000",
        **answers,
    }
    assert client.post(f"{API}/onboarding", json=body, headers=headers).status_code == 200


def test_the_guide_starts_for_beginners(client: TestClient, desk: Desk, sign_up: SignUp) -> None:
    headers = sign_up("nour")
    assert client.get(URL, headers=headers).json() is None
    onboard(client, headers, "beginner", language="en", trader="owl")
    assert client.get(URL, headers=headers).json() == {
        "status": "active",
        "mission": None,
        "step": None,
        "language": "en",
        "trader": "owl",
        "medals": [],
    }


@pytest.mark.parametrize("level", ["intermediate", "advanced"])
def test_the_guide_only_waits_for_other_levels(
    client: TestClient, desk: Desk, sign_up: SignUp, level: str
) -> None:
    headers = sign_up("nour")
    onboard(client, headers, level)
    progress = client.get(URL, headers=headers).json()
    assert (progress["status"], progress["language"], progress["trader"]) == (
        "waiting",
        "fr",
        "fox",
    )


def test_an_older_account_only_meets_the_guide_if_it_asks(
    client: TestClient, sign_up: SignUp
) -> None:
    headers = sign_up("sami")
    assert client.get(URL, headers=headers).json() is None
    started = client.put(URL, json={"status": "active"}, headers=headers).json()
    assert (started["status"], started["mission"]) == ("active", None)


def test_the_progress_follows_the_account(client: TestClient, sign_up: SignUp) -> None:
    sami, nour = sign_up("sami"), sign_up("nour")
    body = {"status": "active", "mission": "buy", "step": "review", "language": "fr"}
    client.put(URL, json=body, headers=sami)
    # Another device of the same user, then another user.
    assert client.get(URL, headers=sami).json() | body == client.get(URL, headers=sami).json()
    assert client.get(URL, headers=nour).json() is None
    client.put(URL, json={**body, "status": "waiting"}, headers=sami)
    later = client.get(URL, headers=sami).json()
    assert (later["status"], later["step"]) == ("waiting", "review")
    closed = client.put(URL, json={"status": "closed", "step": "review"}, headers=sami).json()
    assert (closed["status"], closed["mission"], closed["step"]) == ("closed", None, None)


def test_a_medal_is_given_once_and_kept(client: TestClient, sign_up: SignUp) -> None:
    headers = sign_up("sami")
    client.put(URL, json={"status": "active", "mission": "buy", "step": "gain"}, headers=headers)
    for _ in range(2):
        progress = client.post(f"{URL}/medals/buy", headers=headers).json()
    assert progress["medals"] == ["buy"]
    assert (progress["status"], progress["mission"]) == ("active", None)
    client.put(URL, json={"status": "closed"}, headers=headers)
    assert client.post(f"{URL}/medals/sell", headers=headers).json()["medals"] == ["buy", "sell"]


def test_unknown_values_are_refused(client: TestClient, sign_up: SignUp) -> None:
    headers = sign_up("sami")
    for body in (
        {"status": "done"},
        {"status": "active", "mission": "win"},
        {"status": "active", "mission": "buy", "step": "<b>"},
        {"status": "active", "language": "de"},
    ):
        assert client.put(URL, json=body, headers=headers).status_code == 422, body
    assert client.post(f"{URL}/medals/win", headers=headers).status_code == 422
