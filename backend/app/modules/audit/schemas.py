from datetime import datetime
from typing import Any

from pydantic import BaseModel


class AuditEntry(BaseModel):
    id: int
    created_at: datetime
    username: str | None
    action: str
    entity_type: str
    entity_name: str | None
    before_data: dict[str, Any] | None
    after_data: dict[str, Any] | None
