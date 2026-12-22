from datetime import datetime

from pydantic import BaseModel

from app.modules.sentiment.schemas import Tone


class ArticleRead(BaseModel):
    id: int
    url: str
    title: str
    summary: str | None
    source: str
    published_at: datetime
    is_visible: bool
    symbols: list[str]
    # Empty until the worker has read the article.
    tone: Tone | None


class ArticleUpdate(BaseModel):
    is_visible: bool
