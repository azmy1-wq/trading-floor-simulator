from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.core import mail
from app.modules.auth.models import PasswordReset, RefreshToken
from app.modules.users.models import User
from tests.conftest import PASSWORD

SignUp = Callable[..., dict[str, str]]
AUTH = "/api/v1/auth"
NEW = "another long password"


@pytest.fixture
def mailbox(monkeypatch: pytest.MonkeyPatch) -> list[tuple[str, str]]:
    sent: list[tuple[str, str]] = []
    monkeypatch.setattr(mail, "check_available", lambda: None)
    monkeypatch.setattr(mail, "send", lambda to, subject, body: sent.append((to, body)))
    return sent


def ask(client: TestClient, email: str = "sami@example.com") -> int:
    return client.post(f"{AUTH}/password/forgot", json={"email": email}).status_code


def token_in(message: str) -> str:
    return next(line for line in message.splitlines() if "#" in line).split("#")[1]


def reset(client: TestClient, token: str) -> int:
    body = {"token": token, "new_password": NEW}
    return client.post(f"{AUTH}/password/reset", json=body).status_code


def sign_in(client: TestClient, password: str) -> int:
    body = {"email": "sami@example.com", "password": password}
    return client.post(f"{AUTH}/sign-in", json=body).status_code


def test_the_link_in_the_email_changes_the_password_once(
    client: TestClient, session: Session, sign_up: SignUp, mailbox: list[tuple[str, str]]
) -> None:
    sign_up("sami")
    session.execute(update(User).values(locked_until=datetime.now(UTC) + timedelta(minutes=9)))
    assert ask(client) == 202
    [(address, message)] = mailbox
    assert address == "sami@example.com"
    token = token_in(message)
    assert reset(client, token) == 204
    # The open session ends, the block is lifted, and the link is used up.
    assert client.post(f"{AUTH}/refresh").status_code == 401
    assert sign_in(client, PASSWORD) == 401
    assert sign_in(client, NEW) == 200
    assert reset(client, token) == 422


def test_an_unknown_address_gets_the_same_answer(
    client: TestClient, mailbox: list[tuple[str, str]]
) -> None:
    assert ask(client, "nobody@example.com") == 202
    assert mailbox == []


def test_links_expire_and_are_limited(
    client: TestClient, session: Session, sign_up: SignUp, mailbox: list[tuple[str, str]]
) -> None:
    sign_up("sami")
    for _ in range(5):
        assert ask(client) == 202
    assert len(mailbox) == 3
    session.execute(update(PasswordReset).values(expires_at=datetime.now(UTC)))
    assert reset(client, token_in(mailbox[0][1])) == 422
    assert sign_in(client, PASSWORD) == 200


def test_a_platform_without_email_says_so(client: TestClient) -> None:
    answer = client.post(f"{AUTH}/password/forgot", json={"email": "sami@example.com"})
    assert answer.status_code == 503
    assert "cannot send emails" in answer.json()["error"]["message"]


def test_remember_me_decides_how_long_the_session_lasts(
    client: TestClient, session: Session, sign_up: SignUp
) -> None:
    sign_up("sami")
    body = {"email": "sami@example.com", "password": PASSWORD}
    kept = client.post(f"{AUTH}/sign-in", json={**body, "remember": True})
    assert "max-age" in kept.headers["set-cookie"].lower()
    short = client.post(f"{AUTH}/sign-in", json={**body, "remember": False})
    assert "max-age" not in short.headers["set-cookie"].lower()
    # Renewing the session keeps the choice.
    renewed = client.post(f"{AUTH}/refresh")
    assert "max-age" not in renewed.headers["set-cookie"].lower()
    token = session.query(RefreshToken).order_by(RefreshToken.id.desc()).first()
    assert token is not None
    assert token.expires_at < datetime.now(UTC) + timedelta(hours=13)


def test_the_terms_must_be_accepted(client: TestClient) -> None:
    body = {"username": "sami", "email": "sami@example.com", "password": PASSWORD}
    assert client.post(f"{AUTH}/register", json=body).status_code == 422
