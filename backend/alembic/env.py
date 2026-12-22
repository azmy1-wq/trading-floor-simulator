from sqlalchemy import Connection

from alembic import context
from app.core.database import Base, get_engine
from app.modules import models  # noqa: F401  (registers every table)


def run(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata, compare_type=True)
    with context.begin_transaction():
        context.run_migrations()


if context.is_offline_mode():
    raise SystemExit("Offline migrations are not supported.")

with get_engine().connect() as connection:
    run(connection)
