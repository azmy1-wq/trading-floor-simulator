"""Refresh tokens: creation and revocation. The caller commits."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import hash_token, new_refresh_token
from app.modules.auth.models import RefreshToken


def issue_token(session: Session, user_id: int, family_id: UUID, *, persistent: bool = True) -> str:
    settings = get_settings()
    lifetime = (
        timedelta(days=settings.refresh_token_days)
        if persistent
        else timedelta(hours=settings.short_session_hours)
    )
    token = new_refresh_token()
    session.add(
        RefreshToken(
            user_id=user_id,
            family_id=family_id,
            token_hash=hash_token(token),
            expires_at=datetime.now(UTC) + lifetime,
            is_persistent=persistent,
        )
    )
    return token


def is_open(session: Session, family_id: UUID) -> bool:
    """False after a sign-out, a password change, a theft or the end of its duration."""
    current = select(RefreshToken.id).where(
        RefreshToken.family_id == family_id,
        RefreshToken.revoked_at.is_(None),
        RefreshToken.expires_at > datetime.now(UTC),
    )
    return session.scalar(current.limit(1)) is not None


def revoke_family(session: Session, family_id: UUID) -> bool:
    """End a session. False when it had already ended."""
    ended = session.scalars(
        update(RefreshToken)
        .where(RefreshToken.family_id == family_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
        .returning(RefreshToken.id)
    )
    return ended.first() is not None


def revoke_all_sessions(session: Session, user_id: int) -> None:
    session.execute(
        update(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked_at.is_(None))
        .values(revoked_at=datetime.now(UTC))
    )
