"""Imports every table so that Alembic compares the full schema."""

from app.modules.audit.models import AuditLog
from app.modules.auth.models import RefreshToken
from app.modules.parameters.models import SystemParameter
from app.modules.users.models import Permission, Role, User

__all__ = ["AuditLog", "Permission", "RefreshToken", "Role", "SystemParameter", "User"]
