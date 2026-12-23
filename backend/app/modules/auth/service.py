from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.encryption import lookup_hash
from app.core.errors import ConflictError, InvalidValueError, UnauthorizedError
from app.core.security import (
    create_access_token,
    hash_password,
    hash_token,
    new_refresh_token,
    verify_password,
)
from app.modules.audit import service as audit
from app.modules.auth.models import PasswordReset, RefreshToken
from app.modules.auth.schemas import (
    PasswordChange,
    Registration,
    ResetRequest,
    SignIn,
)
from app.modules.auth.schemas import PasswordReset as NewPasswordRequest
from app.modules.auth.sessions import issue_token, revoke_all_sessions, revoke_family
from app.modules.users.models import User
from app.modules.users.service import DEFAULT_ROLE, get_role

# One message for every case, so that it never reveals whether an account exists.
SIGN_IN_REFUSED = (
    "Incorrect email or password. After several failed attempts, "
    "sign-in is blocked for a few minutes."
)


# Stops someone from filling the mailbox of another person.
RESETS_PER_HOUR = 3


@dataclass(frozen=True)
class Tokens:
    user: User
    access_token: str
    refresh_token: str
    persistent: bool = True


def register(session: Session, data: Registration, ip: str | None) -> Tokens:
    if not data.accept_terms:
        raise InvalidValueError("Accept the terms of use to create an account.")
    user = User(
        role=get_role(session, DEFAULT_ROLE),
        username=data.username,
        email=data.email,
        email_lookup=lookup_hash(data.email),
        full_name=data.full_name or None,
        password_hash=hash_password(data.password),
        experience_level=data.experience_level,
        terms_accepted_at=datetime.now(UTC),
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


def sign_in(session: Session, data: SignIn, ip: str | None) -> Tokens:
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
    refresh_token = issue_token(session, user.id, persistent=data.remember)
    session.commit()
    return Tokens(user, create_access_token(user.id), refresh_token, data.remember)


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
    refresh_token = issue_token(session, user.id, row.family_id, persistent=row.is_persistent)
    session.commit()
    return Tokens(user, create_access_token(user.id), refresh_token, row.is_persistent)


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


@dataclass(frozen=True)
class ResetEmail:
    to: str
    subject: str
    body: str


def request_reset(session: Session, data: ResetRequest, ip: str | None) -> ResetEmail | None:
    """Prepare the email. None when there is nobody to write to: the caller must not say so."""
    settings = get_settings()
    now = datetime.now(UTC)
    user = session.scalar(
        select(User).where(User.email_lookup == lookup_hash(data.email)).with_for_update(of=User)
    )
    if user is None or user.status != "active":
        return None
    recent = session.scalar(
        select(func.count())
        .select_from(PasswordReset)
        .where(
            PasswordReset.user_id == user.id, PasswordReset.created_at > now - timedelta(hours=1)
        )
    )
    if (recent or 0) >= RESETS_PER_HOUR:
        return None
    token = new_refresh_token()
    session.add(
        PasswordReset(
            user_id=user.id,
            token_hash=hash_token(token),
            expires_at=now + timedelta(minutes=settings.password_reset_minutes),
        )
    )
    audit.record(session, "auth.reset_requested", "user", user_id=None, entity_id=user.id, ip=ip)
    session.commit()
    # After the "#", so that no server or log ever receives the token.
    link = f"{settings.public_url.rstrip('/')}/reset-password#{token}"
    return ResetEmail(
        to=user.email,
        subject="Choose a new password",
        body=(
            f"Hello {user.username},\n\n"
            "Someone asked for a new password for your account on the Trading Floor Simulator.\n"
            f"To choose one, open this link within {settings.password_reset_minutes} minutes:\n\n"
            f"{link}\n\n"
            "If it was not you, ignore this email: your password stays the same.\n"
        ),
    )


def reset_password(session: Session, data: NewPasswordRequest, ip: str | None) -> None:
    """Use a link once. Every session ends, and a blocked account can sign in again."""
    now = datetime.now(UTC)
    row = session.scalar(
        select(PasswordReset)
        .where(PasswordReset.token_hash == hash_token(data.token))
        .with_for_update()
    )
    user = session.get(User, row.user_id) if row else None
    if (
        row is None
        or row.used_at is not None
        or row.expires_at <= now
        or user is None
        or user.status != "active"
    ):
        raise InvalidValueError("This link has expired or was already used. Ask for a new one.")
    # Older links to the same account stop working too.
    session.execute(
        update(PasswordReset)
        .where(PasswordReset.user_id == user.id, PasswordReset.used_at.is_(None))
        .values(used_at=now)
    )
    user.password_hash = hash_password(data.new_password)
    user.failed_logins, user.locked_until = 0, None
    revoke_all_sessions(session, user.id)
    audit.record(session, "auth.password_reset", "user", user_id=user.id, entity_id=user.id, ip=ip)
    session.commit()
