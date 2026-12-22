from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.encryption import lookup_hash
from app.core.errors import ConflictError, InvalidValueError, UnauthorizedError
from app.core.security import create_access_token, hash_password, hash_token, verify_password
from app.modules.audit import service as audit
from app.modules.auth.models import RefreshToken
from app.modules.auth.schemas import Credentials, PasswordChange, Registration
from app.modules.auth.sessions import issue_token, revoke_all_sessions, revoke_family
from app.modules.users.models import User
from app.modules.users.service import DEFAULT_ROLE, get_role

# One message for every case, so that it never reveals whether an account exists.
SIGN_IN_REFUSED = (
    "Incorrect email or password. After several failed attempts, "
    "sign-in is blocked for a few minutes."
)


@dataclass(frozen=True)
class Tokens:
    user: User
    access_token: str
    refresh_token: str


def register(session: Session, data: Registration, ip: str | None) -> Tokens:
    user = User(
        role=get_role(session, DEFAULT_ROLE),
        username=data.username,
        email=data.email,
        email_lookup=lookup_hash(data.email),
        full_name=data.full_name or None,
        password_hash=hash_password(data.password),
        experience_level=data.experience_level,
    )
    session.add(user)
    try:
        session.flush()
    except IntegrityError as error:
        session.rollback()
        raise ConflictError("This username or email is already used.") from error
    audit.record(session, "user.registered", "user", user_id=user.id, entity_id=user.id, ip=ip)
    refresh_token = issue_token(session, user.id)
    session.commit()
    return Tokens(user, create_access_token(user.id), refresh_token)


def sign_in(session: Session, data: Credentials, ip: str | None) -> Tokens:
    settings = get_settings()
    now = datetime.now(UTC)
    # The row lock makes simultaneous attempts count one by one.
    user = session.scalar(
        select(User).where(User.email_lookup == lookup_hash(data.email)).with_for_update(of=User)
    )
    correct = verify_password(data.password, user.password_hash if user else None)
    if user is None:
        raise UnauthorizedError(SIGN_IN_REFUSED)
    blocked = user.locked_until is not None and user.locked_until > now
    if blocked or user.status != "active":
        raise UnauthorizedError(SIGN_IN_REFUSED)
    if not correct:
        user.failed_logins += 1
        action = "auth.sign_in_failed"
        if user.failed_logins >= settings.max_failed_logins:
            user.failed_logins = 0
            user.locked_until = now + timedelta(minutes=settings.lockout_minutes)
            action = "auth.sign_in_blocked"
        audit.record(session, action, "user", user_id=None, entity_id=user.id, ip=ip)
        session.commit()
        raise UnauthorizedError(SIGN_IN_REFUSED)
    user.failed_logins = 0
    user.locked_until = None
    audit.record(session, "auth.signed_in", "user", user_id=user.id, entity_id=user.id, ip=ip)
    refresh_token = issue_token(session, user.id)
    session.commit()
    return Tokens(user, create_access_token(user.id), refresh_token)


def _find_token(session: Session, token: str) -> RefreshToken | None:
    return session.scalar(
        select(RefreshToken).where(RefreshToken.token_hash == hash_token(token)).with_for_update()
    )


def refresh(session: Session, token: str | None, ip: str | None) -> Tokens:
    """Replace a refresh token. Each one works once.

    A second use means that the token was copied, so the whole session ends.
    """
    expired = UnauthorizedError("Your session has ended. Please sign in again.")
    row = _find_token(session, token) if token else None
    if row is None:
        raise expired
    if row.revoked_at is not None:
        # Nothing to end after a sign-out, a password change or a locked account.
        if revoke_family(session, row.family_id):
            audit.record(
                session, "auth.token_reused", "user", user_id=None, entity_id=row.user_id, ip=ip
            )
            session.commit()
        raise expired
    user = session.get(User, row.user_id)
    if row.expires_at <= datetime.now(UTC) or user is None or user.status != "active":
        raise expired
    row.revoked_at = datetime.now(UTC)
    refresh_token = issue_token(session, user.id, row.family_id)
    session.commit()
    return Tokens(user, create_access_token(user.id), refresh_token)


def sign_out(session: Session, token: str | None, ip: str | None) -> None:
    row = _find_token(session, token) if token else None
    if row is None or row.revoked_at is not None:
        return
    revoke_family(session, row.family_id)
    audit.record(
        session, "auth.signed_out", "user", user_id=row.user_id, entity_id=row.user_id, ip=ip
    )
    session.commit()


def change_password(session: Session, user: User, data: PasswordChange, ip: str | None) -> Tokens:
    """Change the password and end the user's other sessions."""
    if not verify_password(data.current_password, user.password_hash):
        raise InvalidValueError("The current password is incorrect.")
    user.password_hash = hash_password(data.new_password)
    revoke_all_sessions(session, user.id)
    audit.record(
        session, "auth.password_changed", "user", user_id=user.id, entity_id=user.id, ip=ip
    )
    refresh_token = issue_token(session, user.id)
    session.commit()
    return Tokens(user, create_access_token(user.id), refresh_token)
