from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.modules.audit import service as audit
from app.modules.market.models import Asset
from app.modules.market.providers.base import Article
from app.modules.news.models import NewsArticle, news_assets
from app.modules.news.schemas import ArticleRead
from app.modules.sentiment import service as sentiment
from app.modules.users.models import User


def store_articles(session: Session, asset: Asset, articles: Iterable[Article]) -> int:
    """Save new articles and link them to the asset. Returns how many were new."""
    added = 0
    for article in articles:
        new_id = session.scalar(
            insert(NewsArticle)
            .values(
                url=article.url,
                title=article.title,
                summary=article.summary,
                source=article.source[:100],
                language="en",
                published_at=article.published_at,
            )
            .on_conflict_do_nothing(index_elements=["url"])
            .returning(NewsArticle.id)
        )
        added += new_id is not None
        article_id = new_id or session.scalar(
            select(NewsArticle.id).where(NewsArticle.url == article.url)
        )
        session.execute(
            insert(news_assets)
            .values(article_id=article_id, asset_id=asset.id)
            .on_conflict_do_nothing()
        )
    session.commit()
    return added


def list_articles(
    session: Session, symbol: str | None, include_hidden: bool, offset: int, limit: int
) -> list[ArticleRead]:
    query = select(NewsArticle).order_by(NewsArticle.published_at.desc(), NewsArticle.id.desc())
    if not include_hidden:
        query = query.where(NewsArticle.is_visible)
    if symbol:
        query = query.where(NewsArticle.assets.any(Asset.symbol == symbol.upper()))
    articles = session.scalars(query.offset(offset).limit(limit)).all()
    tones = sentiment.read_tones(session, [article.id for article in articles])
    return [
        ArticleRead(
            id=article.id,
            url=article.url,
            title=article.title,
            summary=article.summary,
            source=article.source,
            published_at=article.published_at,
            is_visible=article.is_visible,
            symbols=sorted(asset.symbol for asset in article.assets),
            tone=tones.get(article.id),
        )
        for article in articles
    ]


def set_visible(
    session: Session, actor: User, article_id: int, visible: bool, ip: str | None
) -> None:
    article = session.get(NewsArticle, article_id)
    if article is None:
        raise NotFoundError("Unknown article.")
    if article.is_visible == visible:
        return
    article.is_visible = visible
    audit.record(
        session,
        "news.updated",
        "article",
        user_id=actor.id,
        entity_id=article.id,
        before={"title": article.title, "visible": not visible},
        after={"title": article.title, "visible": visible},
        ip=ip,
    )
    session.commit()
