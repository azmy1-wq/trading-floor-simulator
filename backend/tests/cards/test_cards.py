from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog
from app.modules.cards.numbers import card_number, check_digit

URL = "/api/v1/card"


@pytest.fixture
def user(sign_up: Callable[..., dict[str, str]]) -> dict[str, str]:
    return sign_up("sami")


def test_the_check_digit() -> None:
    # The public test number of the network.
    assert check_digit("555555555555444") == 4


def test_a_demo_number_is_never_valid() -> None:
    numbers = [card_number(user_id) for user_id in range(1, 200)]
    assert len(set(numbers)) == len(numbers)
    for number in numbers:
        assert len(number) == 16 and number[0] == "5"
        assert int(number[-1]) != check_digit(number[:-1])


def test_the_number_is_hidden_until_asked(
    client: TestClient, session: Session, user: dict[str, str]
) -> None:
    card = client.get(URL, headers=user)
    assert card.json()["balance"] == 25
    secret = client.post(f"{URL}/reveal", headers=user)
    assert secret.headers["cache-control"] == "no-store"
    number = secret.json()["number"]
    assert number not in card.text and card.json()["last_digits"] == number[-4:]
    assert "card.revealed" in set(session.scalars(select(AuditLog.action)))
    # Opening the page again gives no second credit.
    assert client.get(URL, headers=user).json()["balance"] == 25


def test_payments_follow_the_freeze_the_limit_and_the_balance(
    client: TestClient, user: dict[str, str]
) -> None:
    def pay(amount: str) -> tuple[int, str]:
        body = {"merchant": "Coffee shop", "amount": amount}
        answer = client.post(f"{URL}/purchases", json=body, headers=user)
        return answer.status_code, answer.text

    assert client.patch(URL, json={"is_frozen": True}, headers=user).json()["is_frozen"]
    assert pay("5") == (409, pay("5")[1]) and "frozen" in pay("5")[1]
    client.patch(URL, json={"is_frozen": False, "monthly_limit": 10}, headers=user)
    assert pay("4.50")[0] == 201
    assert "limit" in pay("6")[1]
    client.patch(URL, json={"monthly_limit": 500}, headers=user)
    assert "balance" in pay("21")[1]
    card = client.get(URL, headers=user).json()
    assert (card["balance"], card["spent_this_month"]) == (20.5, 4.5)
    assert [entry["amount"] for entry in card["entries"]] == [-4.5, 25]


@pytest.mark.parametrize("body", [{"monthly_limit": 5}, {"monthly_limit": 9999}])
def test_the_limit_has_bounds(
    client: TestClient, user: dict[str, str], body: dict[str, int]
) -> None:
    assert client.patch(URL, json=body, headers=user).status_code == 422
