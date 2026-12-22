from collections.abc import Iterator

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.core.database import get_session
from app.main import create_app


def test_ready_when_schema_is_current(client: TestClient) -> None:
    response = client.get("/api/v1/health/ready")
    body = response.json()
    assert response.status_code == 200
    assert body["database"] == "connected"
    assert body["schema_version"] == body["expected_schema_version"] is not None


def test_not_ready_when_schema_is_behind(client: TestClient, session: Session) -> None:
    session.execute(text("DELETE FROM alembic_version"))
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 503
    assert response.json()["database"] == "connected"


def test_database_down_is_reported() -> None:
    def unreachable() -> Iterator[Session]:
        with Session(create_engine("postgresql+psycopg://x:x@127.0.0.1:1/x")) as session:
            yield session

    app = create_app()
    app.dependency_overrides[get_session] = unreachable
    client = TestClient(app)
    assert client.get("/api/v1/health/live").status_code == 200
    ready = client.get("/api/v1/health/ready")
    assert ready.status_code == 503
    assert ready.json()["database"] == "unreachable"
    sign_in = client.post("/api/v1/auth/sign-in", json={"email": "a@example.com", "password": "x"})
    assert sign_in.status_code == 503
    assert sign_in.json()["error"]["code"] == "database_unavailable"
