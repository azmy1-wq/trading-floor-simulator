from collections.abc import Callable
from datetime import UTC, datetime

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.market.models import Asset
from app.modules.market.providers.base import Article
from app.modules.news.service import store_articles

SignUp = Callable[..., dict[str, str]]
URL = "/api/v1/news"


def add(session: Session, symbol: str, day: int) -> None:
    asset = session.scalars(select(Asset).where(Asset.symbol == symbol)).one()
    moment = datetime(2026, 12, day, tzinfo=UTC)
    article = Article(f"https://example.com/{symbol}", f"About {symbol}", None, "Agency", moment)
    assert store_articles(session, asset, [article]) == 1
    assert store_articles(session, asset, [article]) == 0


def test_news_is_filtered_and_hidden_articles_disappear(
    client: TestClient, session: Session, sign_up: SignUp
) -> None:
    add(session, "AAPL", 1)
    add(session, "GOLD", 2)
    user, admin = sign_up("sami"), sign_up("boss", "administrator")
    titles = [item["title"] for item in client.get(URL, headers=user).json()]
    assert titles == ["About GOLD", "About AAPL"]
    (gold,) = client.get(URL, params={"symbol": "gold"}, headers=user).json()
    assert gold["symbols"] == ["GOLD"]

    answer = client.patch(f"{URL}/{gold['id']}", json={"is_visible": False}, headers=admin)
    assert answer.status_code == 204
    assert client.get(URL, params={"symbol": "GOLD"}, headers=user).json() == []
    # An administrator still sees it, to be able to show it again.
    (hidden,) = client.get(URL, params={"symbol": "GOLD"}, headers=admin).json()
    assert hidden["is_visible"] is False
