from ipaddress import ip_address
from typing import Any

from sqlalchemy import and_, select
from sqlalchemy.orm import Session, aliased

from app.modules.audit.models import AuditLog
from app.modules.audit.schemas import AuditEntry
from app.modules.users.models import User


def record(
    session: Session,
    action: str,
    entity_type: str,
    *,
    user_id: int | None,
    entity_id: int | None = None,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    ip: str | None = None,
) -> None:
    """Add an entry to the caller's transaction, so both are saved or neither.

    Never pass passwords, tokens, emails or full names.
    """
    try:
        address = str(ip_address(ip)) if ip else None
    except ValueError:
        address = None
    session.add(
        AuditLog(
            user_id=user_id,
            action=action,
            entity_type=entity_type,
            entity_id=entity_id,
            before_data=before,
            after_data=after,
            ip_address=address,
        )
    )


def list_entries(session: Session, before_id: int | None, limit: int) -> list[AuditEntry]:
    author, target = aliased(User), aliased(User)
    query = (
        select(AuditLog, author.username, target.username)
        .join(author, author.id == AuditLog.user_id, isouter=True)
        .join(
            target,
            and_(target.id == AuditLog.entity_id, AuditLog.entity_type == "user"),
            isouter=True,
        )
        .order_by(AuditLog.id.desc())
        .limit(limit)
    )
    if before_id is not None:
        query = query.where(AuditLog.id < before_id)
    return [
        AuditEntry(
            id=entry.id,
            created_at=entry.created_at,
            username=username,
            action=entry.action,
            entity_type=entry.entity_type,
            entity_name=target_name,
            before_data=entry.before_data,
            after_data=entry.after_data,
        )
        for entry, username, target_name in session.execute(query)
    ]
