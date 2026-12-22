from datetime import datetime

from pydantic import BaseModel


class ArticleRead(BaseModel):
    id: int
    url: str
    title: str
    summary: str | None
    source: str
    published_at: datetime
    is_visible: bool
    symbols: list[str]


class ArticleUpdate(BaseModel):
    is_visible: bool
