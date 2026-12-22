"""Who is calling, and what they may do.

The account is read from the database on each request, so a locked account or
a changed role takes effect immediately.
"""

from collections.abc import Callable
from enum import StrEnum
from typing import Annotated

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.database import SessionDep
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.security import read_access_token
from app.modules.users.models import User


class Permission(StrEnum):
    """Every permission. A new one also needs a migration that inserts it."""

    USERS_MANAGE = "users.manage"
    ROLES_MANAGE = "roles.manage"
    AUDIT_READ = "audit.read"
    MARKET_READ = "market.read"
    DATA_MANAGE = "data.manage"
    TRADING_USE = "trading.use"
    BACKTESTS_USE = "backtests.use"
    MODELS_MANAGE = "models.manage"
    STRESS_USE = "stress.use"
    STRESS_MANAGE = "stress.manage"
    AGENT_USE = "agent.use"
    ACTUARIAL_USE = "actuarial.use"
    LEARNING_USE = "learning.use"
    LEARNING_MANAGE = "learning.manage"
    PLATFORM_SUPERVISE = "platform.supervise"
    PARAMETERS_READ = "parameters.read"
    PARAMETERS_MANAGE = "parameters.manage"


_bearer = HTTPBearer(auto_error=False)


def get_current_user(
    session: SessionDep,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    user_id = read_access_token(credentials.credentials) if credentials else None
    user = session.get(User, user_id) if user_id is not None else None
    if user is None or user.status != "active":
        raise UnauthorizedError("Please sign in.")
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require(permission: Permission) -> Callable[[User], User]:
    """Dependency that lets through only users who hold the permission."""

    def check(user: CurrentUser) -> User:
        if permission not in user.permission_codes:
            raise ForbiddenError("You do not have access to this feature.")
        return user

    return check


def client_ip(request: Request) -> str | None:
    return request.client.host if request.client else None


ClientIp = Annotated[str | None, Depends(client_ip)]
