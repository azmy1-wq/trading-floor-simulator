"""Tests run on a real PostgreSQL database, separate from the development one."""

import os
from collections.abc import Callable, Iterator
from pathlib import Path

# Must be set before the application reads its settings.
os.environ["DB_NAME"] = os.environ.get("DB_NAME", "trading").removesuffix("_test") + "_test"
os.environ["ENVIRONMENT"] = "test"
# Docker Compose names the local mailbox. No test may write to it.
os.environ["SMTP_HOST"] = ""
# Several threads wait for each other on small data, and make training much slower.
os.environ["OMP_NUM_THREADS"] = os.environ["OPENBLAS_NUM_THREADS"] = "1"
os.environ["APP_SECRET"] = "used-by-automated-tests-only-" + "x" * 16

import psycopg
import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from psycopg import sql
from sqlalchemy.orm import Session

from alembic import command
from app.core.config import get_settings
from app.core.database import get_engine, get_session
from app.main import create_app
from app.modules.auth import service as auth
from app.modules.users.models import User
from app.modules.users.service import get_role

pytest_plugins = ["tests.market.fake_sources", "tests.stress.offline"]


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    return Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))


@pytest.fixture(scope="session")
def database(alembic_config: Config) -> Iterator[None]:
    settings = get_settings()
    name = sql.Identifier(settings.db_name)
    with psycopg.connect(
        host=settings.db_host,
        port=settings.db_port,
        user=settings.db_user,
        password=settings.db_password.get_secret_value(),
        dbname="postgres",
        autocommit=True,
    ) as admin:
        admin.execute(sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(name))
        admin.execute(sql.SQL("CREATE DATABASE {}").format(name))
    command.upgrade(alembic_config, "head")
    yield
    get_engine().dispose()


@pytest.fixture
def session(database: None) -> Iterator[Session]:
    """A session whose changes are undone after each test, commits included."""
    with get_engine().connect() as connection:
        transaction = connection.begin()
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            yield session
        transaction.rollback()


@pytest.fixture
def client(session: Session) -> Iterator[TestClient]:
    app = create_app()
    app.dependency_overrides[get_session] = lambda: session
    with TestClient(app) as client:
        yield client


@pytest.fixture(autouse=True)
def forget_attempts() -> None:
    """Every test calls from the same address."""
    for limit in (
        auth.FAILED_SIGN_INS,
        auth.REGISTRATIONS,
        auth.RESET_REQUESTS,
        auth.WRONG_CURRENT_PASSWORDS,
    ):
        limit.clear()


PASSWORD = "correct horse battery"


@pytest.fixture
def sign_up(client: TestClient, session: Session) -> Callable[..., dict[str, str]]:
    """Create an account and return the headers that identify it."""

    def create(username: str, role: str = "user") -> dict[str, str]:
        answer = client.post(
            "/api/v1/auth/register",
            json={
                "username": username,
                "email": f"{username}@example.com",
                "password": PASSWORD,
                "full_name": "Test Person",
                "accept_terms": True,
            },
        )
        assert answer.status_code == 201, answer.text
        if role != "user":
            user = session.get_one(User, answer.json()["user"]["id"])
            user.role = get_role(session, role)
            session.commit()
        return {"Authorization": f"Bearer {answer.json()['access_token']}"}

    return create
