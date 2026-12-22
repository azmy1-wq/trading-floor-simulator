from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.database import SessionDep
from app.core.permissions import ClientIp, Permission, require
from app.modules.news import service
from app.modules.news.schemas import ArticleRead, ArticleUpdate
from app.modules.users.models import User

router = APIRouter(prefix="/news", tags=["news"])


@router.get("")
def list_articles(
    user: Annotated[User, Depends(require(Permission.MARKET_READ))],
    session: SessionDep,
    symbol: str | None = None,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> list[ArticleRead]:
    """Newest first. Data managers also see the hidden articles."""
    include_hidden = Permission.DATA_MANAGE in user.permission_codes
    return service.list_articles(session, symbol, include_hidden, offset, limit)


@router.patch("/{article_id}", status_code=204)
def update_article(
    article_id: int,
    data: ArticleUpdate,
    actor: Annotated[User, Depends(require(Permission.DATA_MANAGE))],
    session: SessionDep,
    ip: ClientIp,
) -> None:
    service.set_visible(session, actor, article_id, data.is_visible, ip)
