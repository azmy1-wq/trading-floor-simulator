from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

ExperienceLevel = Literal["beginner", "professional"]
FullName = Annotated[str, StringConstraints(strip_whitespace=True, max_length=150)]


class PermissionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    description: str


class RoleRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str
    permissions: list[PermissionRead]


class ProfileRead(BaseModel):
    """What users see about themselves."""

    id: int
    username: str
    email: str
    full_name: str | None
    experience_level: ExperienceLevel
    role: str
    permissions: list[str]


class ProfileUpdate(BaseModel):
    full_name: FullName | None
    experience_level: ExperienceLevel


class DashboardLayout(BaseModel):
    """Panels in display order. The interface knows what each name means."""

    panels: list[Annotated[str, StringConstraints(pattern=r"^[a-z_]{1,40}$")]] = Field(
        max_length=30
    )


class UserRead(BaseModel):
    """What administrators see. Email and full name stay private."""

    id: int
    username: str
    role: str
    experience_level: ExperienceLevel
    status: Literal["active", "locked", "deleted"]
    created_at: datetime


class UserPage(BaseModel):
    total: int
    items: list[UserRead]


class UserUpdate(BaseModel):
    role: str | None = None
    status: Literal["active", "locked"] | None = None


class RolePermissionsUpdate(BaseModel):
    permissions: list[str]
