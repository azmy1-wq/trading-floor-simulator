from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Mode = Literal["model", "rules"]


class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    role: Literal["user", "assistant"]
    content: str
    source: Mode | None
    created_at: datetime


class Conversation(BaseModel):
    # "rules": no API key is set, so prepared answers are used.
    mode: Mode
    messages: list[MessageRead]


class Context(BaseModel):
    """What the user is looking at."""

    symbol: Annotated[str, StringConstraints(pattern=r"^[A-Za-z0-9.=^-]{1,20}$")] | None = None
    lesson_id: int | None = None


class Question(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=1000)]
    context: Context = Field(default_factory=Context)
