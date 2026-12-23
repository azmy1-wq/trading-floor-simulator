from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import jwt
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text, update
from sqlalchemy.orm import Session

from app.core.encryption import derive_key
from app.modules.auth.models import RefreshToken
from app.modules.users.models import User
from tests.conftest import PASSWORD

SignUp = Callable[..., dict[str, str]]
AUTH = "/api/v1/auth"
ME = "/api/v1/users/me"


def sign_in(client: TestClient, username: str, password: str = PASSWORD) -> int:
    body = {"email": f"{username}@example.com", "password": password}
    return client.post(f"{AUTH}/sign-in", json=body).status_code


def test_register_then_sign_in(client: TestClient, sign_up: SignUp) -> None:
    profile = client.get(ME, headers=sign_up("Sami")).json()
    assert profile["username"] == "sami"
    assert profile["role"] == "user"
    assert profile["full_name"] == "Test Person"
    upper = {"email": "SAMI@Example.com", "password": PASSWORD}
    assert client.post(f"{AUTH}/sign-in", json=upper).status_code == 200


def test_duplicate_and_weak_registrations_are_refused(client: TestClient, sign_up: SignUp) -> None:
    sign_up("sami")
    body = {
        "username": "other",
        "email": "Sami@example.com",
        "password": PASSWORD,
        "accept_terms": True,
    }
    assert client.post(f"{AUTH}/register", json=body).status_code == 409
    weak = client.post(
        f"{AUTH}/register", json={"username": "a b", "email": "x", "password": "hunter2"}
    )
    assert weak.status_code == 422
    assert "hunter2" not in weak.text


def test_visitors_cannot_choose_their_role(client: TestClient) -> None:
    body = {
        "username": "eve",
        "email": "eve@example.com",
        "password": PASSWORD,
        "role": "administrator",
        "role_id": 1,
        "accept_terms": True,
    }
    assert client.post(f"{AUTH}/register", json=body).json()["user"]["role"] == "user"


def test_wrong_password_and_unknown_account_look_the_same(
    client: TestClient, sign_up: SignUp
) -> None:
    sign_up("sami")
    wrong = {"email": "sami@example.com", "password": "wrong"}
    unknown = {"email": "nobody@example.com", "password": "wrong"}
    first = client.post(f"{AUTH}/sign-in", json=wrong)
    second = client.post(f"{AUTH}/sign-in", json=unknown)
    assert first.status_code == second.status_code == 401
    assert first.json() == second.json()


def test_repeated_failures_block_sign_in_for_a_while(
    client: TestClient, session: Session, sign_up: SignUp
) -> None:
    sign_up("sami")
    for _ in range(5):
        assert sign_in(client, "sami", "wrong") == 401
    assert sign_in(client, "sami") == 401
    session.execute(update(User).values(locked_until=datetime.now(UTC) - timedelta(seconds=1)))
    assert sign_in(client, "sami") == 200


@pytest.mark.parametrize("case", ["expired", "forged", "unsigned", "garbage", "no session"])
def test_bad_access_tokens_are_refused(client: TestClient, sign_up: SignUp, case: str) -> None:
    sign_up("sami")
    user_id = client.post(f"{AUTH}/refresh").json()["user"]["id"]
    now = datetime.now(UTC)
    claims = {"sub": str(user_id), "sid": str(uuid4()), "exp": now + timedelta(minutes=5)}
    token = {
        "expired": jwt.encode(
            claims | {"exp": now - timedelta(seconds=1)}, derive_key("access-token"), "HS256"
        ),
        "forged": jwt.encode(claims, b"x" * 32, "HS256"),
        "unsigned": jwt.encode(claims, None, "none"),
        "garbage": "abc",
        "no session": jwt.encode(claims, derive_key("access-token"), "HS256"),
    }[case]
    assert client.get(ME, headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_a_reused_refresh_token_ends_the_session(client: TestClient, sign_up: SignUp) -> None:
    admin = sign_up("boss", "administrator")
    sign_up("sami")
    stolen = client.cookies["refresh_token"]
    assert client.post(f"{AUTH}/refresh").status_code == 200
    current = client.cookies["refresh_token"]
    assert current != stolen
    client.cookies.clear()
    for token in (stolen, current):
        answer = client.post(f"{AUTH}/refresh", headers={"Cookie": f"refresh_token={token}"})
        assert answer.status_code == 401
    actions = [e["action"] for e in client.get("/api/v1/audit", headers=admin).json()]
    assert actions.count("auth.token_reused") == 1


def test_refresh_cookie_is_protected(client: TestClient) -> None:
    body = {
        "username": "sami",
        "email": "sami@example.com",
        "password": PASSWORD,
        "accept_terms": True,
    }
    cookie = client.post(f"{AUTH}/register", json=body).headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=strict" in cookie
    assert "path=/api/v1/auth" in cookie


def test_expired_refresh_token_is_refused(
    client: TestClient, session: Session, sign_up: SignUp
) -> None:
    sign_up("sami")
    session.execute(update(RefreshToken).values(expires_at=datetime.now(UTC)))
    assert client.post(f"{AUTH}/refresh").status_code == 401


def test_sign_out_ends_the_session(client: TestClient, sign_up: SignUp) -> None:
    headers = sign_up("sami")
    token = client.cookies["refresh_token"]
    assert client.post(f"{AUTH}/sign-out").status_code == 204
    assert "refresh_token" not in client.cookies
    # The access token was still valid for some minutes.
    assert client.get(ME, headers=headers).status_code == 401
    answer = client.post(f"{AUTH}/refresh", headers={"Cookie": f"refresh_token={token}"})
    assert answer.status_code == 401


def test_password_change_ends_other_sessions(client: TestClient, sign_up: SignUp) -> None:
    headers = sign_up("sami")
    other_device = client.cookies["refresh_token"]
    url, new = f"{AUTH}/password", "another long password"
    wrong = {"current_password": "wrong", "new_password": new}
    assert client.put(url, json=wrong, headers=headers).status_code == 422
    right = {"current_password": PASSWORD, "new_password": new}
    assert client.put(url, json=right, headers=headers).status_code == 200
    assert client.get(ME, headers=headers).status_code == 401
    assert client.post(f"{AUTH}/refresh").status_code == 200
    client.cookies.clear()
    answer = client.post(f"{AUTH}/refresh", headers={"Cookie": f"refresh_token={other_device}"})
    assert answer.status_code == 401
    assert sign_in(client, "sami") == 401
    assert sign_in(client, "sami", new) == 200


def test_personal_data_is_unreadable_in_the_database(session: Session, sign_up: SignUp) -> None:
    sign_up("sami")
    row = session.execute(
        text("SELECT email_encrypted, email_lookup, full_name_encrypted, password_hash FROM users")
    ).one()
    stored = b"".join(bytes(value) for value in row[:3])
    assert b"sami" not in stored and b"example" not in stored and b"Person" not in stored
    assert row.password_hash.startswith("$argon2id$")


def test_programs_that_try_many_accounts_are_stopped(client: TestClient, sign_up: SignUp) -> None:
    sign_up("sami")
    # A right password does not use up the attempts.
    for _ in range(3):
        assert sign_in(client, "sami") == 200
    for number in range(30):
        assert sign_in(client, f"guess{number}", "wrong") == 401
    body = {"email": "sami@example.com", "password": PASSWORD}
    answer = client.post(f"{AUTH}/sign-in", json=body)
    assert answer.status_code == 429
    assert 0 < int(answer.headers["retry-after"]) <= 600


def test_an_open_session_does_not_allow_guessing_the_password(
    client: TestClient, sign_up: SignUp
) -> None:
    headers = sign_up("sami")
    body = {"current_password": "wrong", "new_password": "another long password"}
    answers = [client.put(f"{AUTH}/password", json=body, headers=headers) for _ in range(6)]
    assert [answer.status_code for answer in answers] == [422] * 5 + [429]


@pytest.mark.parametrize("password", ["password123", "azertyuiop", "aaaaaaaaaaaa", "sami.bensalah"])
def test_passwords_that_are_easy_to_guess_are_refused(client: TestClient, password: str) -> None:
    body = {
        "username": "sami.bensalah",
        "email": "sami@example.com",
        "password": password,
        "accept_terms": True,
    }
    answer = client.post(f"{AUTH}/register", json=body)
    assert answer.status_code == 422
    assert "easy to guess" in answer.json()["error"]["message"]


def test_private_answers_are_not_kept_by_the_browser(client: TestClient, sign_up: SignUp) -> None:
    answer = client.get(ME, headers=sign_up("sami"))
    assert answer.headers["cache-control"] == "no-store"
    assert answer.headers["x-content-type-options"] == "nosniff"
