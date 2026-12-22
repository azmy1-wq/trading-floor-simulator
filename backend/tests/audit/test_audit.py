from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

SignUp = Callable[..., dict[str, str]]


@pytest.mark.parametrize(
    "statement",
    ["UPDATE audit_logs SET action = 'x'", "DELETE FROM audit_logs", "TRUNCATE audit_logs"],
)
def test_history_cannot_be_rewritten(session: Session, sign_up: SignUp, statement: str) -> None:
    sign_up("sami")
    with pytest.raises(DBAPIError, match="append-only"):
        session.execute(text(statement))


def test_sign_in_events_are_recorded_page_by_page(client: TestClient, sign_up: SignUp) -> None:
    admin = sign_up("boss", "administrator")
    for password in ("wrong", "correct horse battery"):
        body = {"email": "boss@example.com", "password": password}
        client.post("/api/v1/auth/sign-in", json=body)
    newest = client.get("/api/v1/audit", params={"limit": 2}, headers=admin).json()
    assert [entry["action"] for entry in newest] == ["auth.signed_in", "auth.sign_in_failed"]
    older = client.get("/api/v1/audit", params={"before_id": newest[-1]["id"]}, headers=admin)
    assert [entry["action"] for entry in older.json()] == ["user.registered"]
