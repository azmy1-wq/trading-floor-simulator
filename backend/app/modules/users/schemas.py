from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.modules.guide.schemas import Language, Trader

ExperienceLevel = Literal["beginner", "intermediate", "advanced"]
Interest = Literal["stocks", "bonds", "forex", "commodities", "portfolio_management"]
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
    interests: list[Interest]
    starting_capital: float | None
    is_onboarded: bool
    created_at: datetime
    role: str
    permissions: list[str]


class ProfileUpdate(BaseModel):
    """What is left out stays the same."""

    full_name: FullName | None
    experience_level: ExperienceLevel
    interests: list[Interest] | None = None


class CapitalLimits(BaseModel):
    """What the user may choose as virtual capital."""

    smallest: float
    largest: float
    default: float


class Onboarding(BaseModel):
    """The answers of the first visit. The interests can wait: the profile asks for them."""

    full_name: FullName | None
    experience_level: ExperienceLevel
    interests: list[Interest] = []
    language: Language = "fr"
    trader: Trader = "fox"
    starting_capital: Annotated[Decimal, Field(gt=0, max_digits=18, decimal_places=2)]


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
