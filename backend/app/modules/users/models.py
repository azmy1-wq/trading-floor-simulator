from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Identity,
    LargeBinary,
    Numeric,
    SmallInteger,
    String,
    Table,
    Text,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.encryption import EncryptedText

role_permissions = Table(
    "role_permissions",
    Base.metadata,
    Column("role_id", ForeignKey("roles.id"), primary_key=True),
    Column("permission_id", ForeignKey("permissions.id"), primary_key=True),
)


class Permission(Base):
    __tablename__ = "permissions"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    code: Mapped[str] = mapped_column(String(80), unique=True)
    description: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    name: Mapped[str] = mapped_column(String(50), unique=True)
    description: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    permissions: Mapped[list[Permission]] = relationship(
        secondary=role_permissions, order_by=Permission.code, lazy="selectin"
    )


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        CheckConstraint("status IN ('active', 'locked', 'deleted')", name="status"),
        CheckConstraint(
            "experience_level IN ('beginner', 'intermediate', 'advanced')",
            name="experience_level",
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"), index=True)
    username: Mapped[str] = mapped_column(String(50), unique=True)
    email: Mapped[str] = mapped_column("email_encrypted", EncryptedText("users.email"))
    email_lookup: Mapped[bytes] = mapped_column(LargeBinary, unique=True)
    full_name: Mapped[str | None] = mapped_column(
        "full_name_encrypted", EncryptedText("users.full_name")
    )
    password_hash: Mapped[str] = mapped_column(String(255))
    experience_level: Mapped[str] = mapped_column(String(20))
    dashboard_config: Mapped[dict[str, Any]] = mapped_column(
        JSONB, server_default=text("'{}'::jsonb")
    )
    # Empty until the user has answered the questions of the first visit.
    onboarded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    interests: Mapped[list[str]] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    # Cash proposed for new portfolios. Empty: the platform's amount.
    starting_capital: Mapped[Decimal | None] = mapped_column(Numeric(18, 2))
    terms_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    notifications_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    status: Mapped[str] = mapped_column(String(20), server_default="active")
    failed_logins: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    role: Mapped[Role] = relationship(lazy="joined")

    @property
    def permission_codes(self) -> set[str]:
        return {permission.code for permission in self.role.permissions}
