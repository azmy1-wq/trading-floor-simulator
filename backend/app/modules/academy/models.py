from datetime import datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Identity,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class VideoLesson(Base):
    __tablename__ = "video_lessons"
    __table_args__ = (
        CheckConstraint("level IN ('beginner', 'intermediate', 'advanced')", name="level"),
        UniqueConstraint("category", "position"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    category: Mapped[str] = mapped_column(String(20))
    position: Mapped[int] = mapped_column(SmallInteger)
    level: Mapped[str] = mapped_column(String(20))
    title: Mapped[str] = mapped_column(String(200))
    summary: Mapped[str] = mapped_column(Text)
    minutes: Mapped[int] = mapped_column(SmallInteger)
    # Empty: the interface plays the transcript as slides.
    video_url: Mapped[str | None] = mapped_column(Text)
    transcript: Mapped[str] = mapped_column(Text)
    takeaways: Mapped[list[str]] = mapped_column(JSONB)
    # The right answers are never sent to the browser before the user's own.
    questions: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    is_published: Mapped[bool] = mapped_column(Boolean)


class VideoProgress(Base):
    """A lesson is complete once it is watched and its quiz is passed."""

    __tablename__ = "video_progress"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    lesson_id: Mapped[int] = mapped_column(ForeignKey("video_lessons.id"), primary_key=True)
    watched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Best share of right answers.
    quiz_score: Mapped[float | None] = mapped_column(Float)
    passed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
