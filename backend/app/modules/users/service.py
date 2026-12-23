from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, ForbiddenError, InvalidValueError, NotFoundError
from app.modules.audit import service as audit
from app.modules.auth.sessions import revoke_all_sessions
from app.modules.users.models import Permission, Role, User
from app.modules.users.schemas import ProfileRead, ProfileUpdate, UserPage, UserRead, UserUpdate

ADMIN_ROLE = "administrator"
DEFAULT_ROLE = "user"
# Without these, nobody could repair the accounts.
ADMIN_MINIMUM = {"users.manage", "roles.manage"}


def to_profile(user: User) -> ProfileRead:
    return ProfileRead(
        id=user.id,
        username=user.username,
        email=user.email,
        full_name=user.full_name,
        experience_level=user.experience_level,
        interests=user.interests,
        starting_capital=None if user.starting_capital is None else float(user.starting_capital),
        is_onboarded=user.onboarded_at is not None,
        created_at=user.created_at,
        role=user.role.name,
        permissions=sorted(user.permission_codes),
    )


def to_read(user: User) -> UserRead:
    return UserRead(
        id=user.id,
        username=user.username,
        role=user.role.name,
        experience_level=user.experience_level,
        status=user.status,
        created_at=user.created_at,
    )


def get_role(session: Session, name: str) -> Role:
    role = session.scalar(select(Role).where(Role.name == name))
    if role is None:
        raise NotFoundError(f"Unknown role: {name}")
    return role


def update_profile(session: Session, user: User, data: ProfileUpdate) -> User:
    user.full_name = data.full_name or None
    user.experience_level = data.experience_level
    if data.interests is not None:
        user.interests = list(dict.fromkeys(data.interests))
    session.commit()
    return user


def list_users(session: Session, search: str, offset: int, limit: int) -> UserPage:
    query = select(User)
    if search:
        query = query.where(User.username.icontains(search, autoescape=True))
    total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
    users = session.scalars(query.order_by(User.username).offset(offset).limit(limit))
    return UserPage(total=total, items=[to_read(user) for user in users])


def _check_rank(actor: User, role: Role) -> None:
    """Whoever manages accounts must not give, nor take, more than they hold."""
    if not {permission.code for permission in role.permissions} <= actor.permission_codes:
        raise ForbiddenError(
            f"The role '{role.name}' has permissions that you do not have. Ask an administrator."
        )


def update_user(
    session: Session, actor: User, user_id: int, data: UserUpdate, ip: str | None
) -> User:
    if user_id == actor.id:
        raise ConflictError("You cannot change your own role or status.")
    user = session.get(User, user_id, with_for_update={"of": User})
    if user is None or user.status == "deleted":
        raise NotFoundError("Unknown user.")
    _check_rank(actor, user.role)
    before = {"role": user.role.name, "status": user.status}
    if data.role is not None:
        role = get_role(session, data.role)
        _check_rank(actor, role)
        user.role = role
    if data.status is not None:
        user.status = data.status
        user.failed_logins = 0
        user.locked_until = None
        if data.status == "locked":
            revoke_all_sessions(session, user.id)
    after = {"role": user.role.name, "status": user.status}
    if after != before:
        audit.record(
            session,
            "user.updated",
            "user",
            user_id=actor.id,
            entity_id=user.id,
            before=before,
            after=after,
            ip=ip,
        )
    session.commit()
    return user


def list_roles(session: Session) -> Sequence[Role]:
    return session.scalars(select(Role).order_by(Role.name)).all()


def list_permissions(session: Session) -> Sequence[Permission]:
    return session.scalars(select(Permission).order_by(Permission.code)).all()


def set_role_permissions(
    session: Session, actor: User, role_id: int, codes: list[str], ip: str | None
) -> Role:
    role = session.get(Role, role_id)
    if role is None:
        raise NotFoundError("Unknown role.")
    wanted = set(codes)
    permissions = [p for p in list_permissions(session) if p.code in wanted]
    unknown = wanted - {p.code for p in permissions}
    if unknown:
        raise InvalidValueError(f"Unknown permissions: {', '.join(sorted(unknown))}")
    if role.name == ADMIN_ROLE and not wanted >= ADMIN_MINIMUM:
        raise ConflictError("Administrators must keep the management of users and roles.")
    before = sorted(p.code for p in role.permissions)
    role.permissions = permissions
    audit.record(
        session,
        "role.permissions_changed",
        "role",
        user_id=actor.id,
        entity_id=role.id,
        before={"role": role.name, "permissions": before},
        after={"role": role.name, "permissions": sorted(wanted)},
        ip=ip,
    )
    session.commit()
    return role


def save_dashboard(session: Session, user: User, panels: list[str]) -> None:
    # Layouts of the first interface stay under "panels": its panels had other names.
    user.dashboard_config = {**user.dashboard_config, "overview": list(dict.fromkeys(panels))}
    session.commit()
