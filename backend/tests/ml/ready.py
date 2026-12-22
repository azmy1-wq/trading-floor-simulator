"""Trained models kept for a whole folder of tests, because training takes seconds."""

from collections.abc import Iterator

import pytest
from sqlalchemy import Connection
from sqlalchemy.orm import Session

from app.core.database import get_engine
from app.modules.market import importer
from app.modules.ml import service
from tests.market.fake_sources import FakeSources
from tests.stress.offline import disconnect


@pytest.fixture(scope="package")
def trained_connection(database: None) -> Iterator[Connection]:
    with get_engine().connect() as connection, pytest.MonkeyPatch.context() as patch:
        transaction = connection.begin()
        sources = FakeSources()
        sources.online = False
        sources.install(patch)
        disconnect(patch)
        patch.setattr(importer, "YEARS", 3)
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            importer.run(session, {})
            service.update(session, {})
            session.commit()
        yield connection
        transaction.rollback()


@pytest.fixture
def session(trained_connection: Connection) -> Iterator[Session]:
    """Replaces the usual empty session: only the changes of each test are undone."""
    savepoint = trained_connection.begin_nested()
    with Session(trained_connection, join_transaction_mode="create_savepoint") as session:
        yield session
    savepoint.rollback()
