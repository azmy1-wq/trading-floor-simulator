from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.database import SessionDep
from app.core.permissions import ClientIp, CurrentUser, Permission, require
from app.modules.users import service
from app.modules.users.models import User
from app.modules.users.schemas import (
    DashboardLayout,
    PermissionRead,
    ProfileRead,
    ProfileUpdate,
    RolePermissionsUpdate,
    RoleRead,
    UserPage,
    UserRead,
    UserUpdate,
)

UserManager = Annotated[User, Depends(require(Permission.USERS_MANAGE))]
RoleManager = Annotated[User, Depends(require(Permission.ROLES_MANAGE))]

router = APIRouter(tags=["users"])


@router.get("/users/me")
def read_profile(user: CurrentUser) -> ProfileRead:
    return service.to_profile(user)


@router.put("/users/me")
def update_profile(data: ProfileUpdate, user: CurrentUser, session: SessionDep) -> ProfileRead:
    return service.to_profile(service.update_profile(session, user, data))


@router.get("/users/me/dashboard")
def read_dashboard(user: CurrentUser) -> DashboardLayout | None:
    """Empty until the user changes the default layout."""
    panels = user.dashboard_config.get("overview")
    return None if panels is None else DashboardLayout(panels=panels)


@router.put("/users/me/dashboard")
def save_dashboard(
    data: DashboardLayout, user: CurrentUser, session: SessionDep
) -> DashboardLayout:
    service.save_dashboard(session, user, data.panels)
    return data


@router.get("/users")
def list_users(
    _: UserManager,
    session: SessionDep,
    search: str = "",
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
) -> UserPage:
    return service.list_users(session, search, offset, limit)


@router.patch("/users/{user_id}")
def update_user(
    user_id: int, data: UserUpdate, actor: UserManager, session: SessionDep, ip: ClientIp
) -> UserRead:
    return service.to_read(service.update_user(session, actor, user_id, data, ip))


@router.get("/roles")
def list_roles(_: UserManager, session: SessionDep) -> list[RoleRead]:
    return [RoleRead.model_validate(role) for role in service.list_roles(session)]


@router.get("/permissions")
def list_permissions(_: RoleManager, session: SessionDep) -> list[PermissionRead]:
    return [PermissionRead.model_validate(p) for p in service.list_permissions(session)]


@router.put("/roles/{role_id}/permissions")
def set_role_permissions(
    role_id: int,
    data: RolePermissionsUpdate,
    actor: RoleManager,
    session: SessionDep,
    ip: ClientIp,
) -> RoleRead:
    return RoleRead.model_validate(
        service.set_role_permissions(session, actor, role_id, data.permissions, ip)
    )
