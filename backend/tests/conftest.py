"""Tests run on a real PostgreSQL database, separate from the development one."""

import os
from collections.abc import Iterator
from pathlib import Path

# Must be set before the application reads its settings.
os.environ["DB_NAME"] = os.environ.get("DB_NAME", "trading").removesuffix("_test") + "_test"
os.environ["ENVIRONMENT"] = "test"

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
