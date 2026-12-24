from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, String, func, text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class GuideProgress(Base):
    """Where a user stands in the guide. Accounts older than the guide have no row."""

    __tablename__ = "guide_progress"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'waiting', 'closed')", name="status"),
        CheckConstraint("language IN ('fr', 'en')", name="language"),
        CheckConstraint("trader IN ('fox', 'owl', 'panda')", name="trader"),
    )

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    # active: on the screen. waiting: proposed on the dashboard. closed: only in Help.
    status: Mapped[str] = mapped_column(String(10))
    # Active without a mission: the map of missions is open.
    mission: Mapped[str | None] = mapped_column(String(20))
    step: Mapped[str | None] = mapped_column(String(30))
    language: Mapped[str] = mapped_column(String(2), server_default="fr")
    trader: Mapped[str] = mapped_column(String(10), server_default="fox")
    medals: Mapped[list[str]] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )
