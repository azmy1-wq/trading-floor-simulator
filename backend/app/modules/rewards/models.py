from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Identity,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class LearningDay(Base):
    """A day on which the user finished something. Streaks are calculated from these rows."""

    __tablename__ = "learning_days"

    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)


class RewardPoint(Base):
    """Points for one achievement. The unique key makes it count once."""

    __tablename__ = "reward_points"
    __table_args__ = (
        CheckConstraint(
            "source IN ('video', 'video_quiz', 'course_quiz', 'streak')", name="source"
        ),
        CheckConstraint("points > 0", name="points"),
        UniqueConstraint("user_id", "source", "source_id"),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    source: Mapped[str] = mapped_column(String(20))
    source_id: Mapped[int] = mapped_column(BigInteger)
    label: Mapped[str] = mapped_column(String(250))
    points: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RewardClaim(Base):
    __tablename__ = "reward_claims"
    __table_args__ = (
        CheckConstraint("status IN ('pending', 'paid', 'refused')", name="status"),
        # One prize per user. After a refusal, the user can ask again.
        Index(
            "uq_reward_claims_active",
            "user_id",
            unique=True,
            postgresql_where=text("status <> 'refused'"),
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    amount: Mapped[Decimal] = mapped_column(Numeric(18, 2))
    status: Mapped[str] = mapped_column(String(10), server_default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decided_by: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
