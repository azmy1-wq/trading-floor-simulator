from typing import Annotated, Literal

from pydantic import AfterValidator, BaseModel, EmailStr, Field, StringConstraints

from app.modules.users.schemas import ExperienceLevel, FullName, ProfileRead

Email = Annotated[EmailStr, AfterValidator(str.lower)]
Username = Annotated[
    str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9_.-]{3,50}$", to_lower=True)
]
NewPassword = Annotated[str, Field(min_length=10, max_length=128)]
Password = Annotated[str, Field(max_length=128)]


class Registration(BaseModel):
    username: Username
    email: Email
    password: NewPassword
    full_name: FullName | None = None
    experience_level: ExperienceLevel = "beginner"
    accept_terms: bool = False


class Credentials(BaseModel):
    email: Email
    password: Password


class SignIn(Credentials):
    remember: bool = True


class ResetRequest(BaseModel):
    email: Email


class PasswordReset(BaseModel):
    token: Annotated[str, Field(min_length=20, max_length=100)]
    new_password: NewPassword


class PasswordChange(BaseModel):
    current_password: Password
    new_password: NewPassword


class SignedIn(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105  (a token type, not a password)
    user: ProfileRead
