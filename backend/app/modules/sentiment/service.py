import hashlib
from collections import Counter, defaultdict
from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.modules.market.models import Asset
from app.modules.ml import registry
from app.modules.ml.models import ModelVersion
from app.modules.news.models import NewsArticle, news_assets
from app.modules.sentiment.models import NewsSentiment
from app.modules.sentiment.schemas import AssetTone, Tone
from app.modules.sentiment.words import LISTING, NEGATIVE, POSITIVE, read_tone

# Articles per asset in the summary.
LATEST = 20


def _current_version(session: Session) -> ModelVersion:
    """The word list is versioned like a trained model."""
    digest = hashlib.sha256(LISTING.encode()).hexdigest()
    active = registry.active_version(session, registry.TONE)
    if active is not None and active.settings["checksum"] == digest:
        return active
    return registry.add_version(
        session,
        registry.TONE,
        algorithm="word_list",
        settings={"checksum": digest},
        features=[],
        metrics={"positive_words": len(POSITIVE), "negative_words": len(NEGATIVE)},
    )


def read_new_articles(session: Session) -> int:
    """Give a tone to each article that has none. Returns how many."""
    version = _current_version(session)
    done = select(NewsSentiment.article_id).where(NewsSentiment.model_version_id == version.id)
    articles = session.scalars(
        select(NewsArticle).where(NewsArticle.id.not_in(done), NewsArticle.language == "en")
    ).all()
    for article in articles:
        tone = read_tone(f"{article.title}. {article.summary or ''}")
        session.execute(
            insert(NewsSentiment).values(
                article_id=article.id, model_version_id=version.id, **tone.model_dump()
            )
        )
    return len(articles)


def read_tones(session: Session, article_ids: Sequence[int]) -> dict[int, Tone]:
    version = registry.active_version(session, registry.TONE)
    if version is None:
        return {}
    rows = session.scalars(
        select(NewsSentiment).where(
            NewsSentiment.model_version_id == version.id,
            NewsSentiment.article_id.in_(article_ids),
        )
    )
    return {
        row.article_id: Tone.model_validate(
            {"label": row.label, "score": row.score, "words": row.words}
        )
        for row in rows
    }


def read_asset_tones(session: Session) -> list[AssetTone]:
    """Tone of the latest visible articles of each asset, the most positive first."""
    version = registry.active_version(session, registry.TONE)
    if version is None:
        return []
    rank = func.row_number().over(
        partition_by=news_assets.c.asset_id,
        order_by=(NewsArticle.published_at.desc(), NewsArticle.id.desc()),
    )
    ranked = (
        select(news_assets.c.asset_id, NewsSentiment.label, NewsSentiment.score, rank.label("rank"))
        .join(NewsArticle, NewsArticle.id == news_assets.c.article_id)
        .join(NewsSentiment, NewsSentiment.article_id == NewsArticle.id)
        .where(NewsArticle.is_visible, NewsSentiment.model_version_id == version.id)
        .subquery()
    )
    labels: dict[tuple[str, str], Counter[str]] = defaultdict(Counter)
    scores: dict[tuple[str, str], list[float]] = defaultdict(list)
    for symbol, name, label, score in session.execute(
        select(Asset.symbol, Asset.name, ranked.c.label, ranked.c.score)
        .join(ranked, ranked.c.asset_id == Asset.id)
        .where(Asset.is_active, ranked.c.rank <= LATEST)
    ):
        labels[symbol, name][label] += 1
        scores[symbol, name].append(score)
    tones = [
        AssetTone(
            symbol=symbol,
            name=name,
            positive=counts["positive"],
            neutral=counts["neutral"],
            negative=counts["negative"],
            score=sum(scores[symbol, name]) / len(scores[symbol, name]),
        )
        for (symbol, name), counts in labels.items()
    ]
    return sorted(tones, key=lambda tone: (-tone.score, tone.symbol))
