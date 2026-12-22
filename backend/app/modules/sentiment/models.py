from typing import Any

from sqlalchemy import Float, ForeignKey, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class NewsSentiment(Base):
    """Tone of an article, given by one version of the model."""

    __tablename__ = "news_sentiments"

    article_id: Mapped[int] = mapped_column(ForeignKey("news_articles.id"), primary_key=True)
    model_version_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id"), primary_key=True)
    label: Mapped[str] = mapped_column(String(10))
    # From -1, only negative words, to 1, only positive ones.
    score: Mapped[float] = mapped_column(Float)
    # The words behind the score, each with +1 or -1.
    words: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
