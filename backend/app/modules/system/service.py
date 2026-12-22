from functools import lru_cache
from pathlib import Path

from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

from app.modules.jobs.service import worker_is_alive
from app.modules.system.schemas import Readiness

BACKEND_DIR = Path(__file__).resolve().parents[3]


@lru_cache
def expected_schema_version() -> str | None:
    config = Config()
    config.set_main_option("script_location", str(BACKEND_DIR / "alembic"))
    return ScriptDirectory.from_config(config).get_current_head()


def check_readiness(session: Session) -> Readiness:
    """The API is ready when the database answers and its schema is up to date."""
    expected = expected_schema_version()
    try:
        current = MigrationContext.configure(session.connection()).get_current_revision()
    except OperationalError:
        return Readiness(
            status="unavailable",
            database="unreachable",
            schema_version=None,
            expected_schema_version=expected,
            worker="stopped",
        )
    # An older schema may not have the table that is read next.
    alive = current == expected and worker_is_alive(session)
    return Readiness(
        status="ok" if current == expected else "unavailable",
        database="connected",
        schema_version=current,
        expected_schema_version=expected,
        worker="running" if alive else "stopped",
    )
