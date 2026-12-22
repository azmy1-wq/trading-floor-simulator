"""Commands run by the person who installs the platform.

python -m app.cli make-admin <username>
"""

import argparse
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import get_engine
from app.core.errors import AppError, NotFoundError
from app.modules.audit import service as audit
from app.modules.users.models import User
from app.modules.users.service import ADMIN_ROLE, get_role


def make_admin(session: Session, username: str) -> None:
    user = session.scalar(select(User).where(User.username == username.lower()))
    if user is None:
        raise NotFoundError(f"No account named '{username}'. Create it in the application first.")
    before = {"role": user.role.name}
    user.role = get_role(session, ADMIN_ROLE)
    audit.record(
        session,
        "user.updated",
        "user",
        user_id=None,
        entity_id=user.id,
        before=before,
        after={"role": ADMIN_ROLE, "source": "command line"},
    )
    session.commit()


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m app.cli")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("make-admin", help="give an account the administrator role").add_argument(
        "username"
    )
    arguments = parser.parse_args()
    with Session(get_engine()) as session:
        try:
            make_admin(session, arguments.username)
        except AppError as error:
            sys.exit(error.message)
    print(f"{arguments.username} is now an administrator.")


if __name__ == "__main__":
    main()
