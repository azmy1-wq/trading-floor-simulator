from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.news.models import NewsArticle
from app.modules.sentiment import service
from app.modules.sentiment.words import NEGATIVE, POSITIVE, read_tone
from tests.market.fake_sources import FakeSources


@pytest.mark.parametrize(
    ("text", "label"),
    [
        ("Apple shares surge after strong results", "positive"),
        ("Oil plunges on recession fears", "negative"),
        ("Stocks sell-off deepens", "negative"),
        ("Company announces the date of its annual meeting", "neutral"),
        ("Profit rises but outlook is weak, warns bank", "neutral"),
        ("Growth is not strong", "neutral"),
        ("The bank isn’t profitable", "negative"),
        ("Regulator finds no fraud", "positive"),
    ],
)
def test_tone_of_a_text(text: str, label: str) -> None:
    assert read_tone(text).label == label


def test_the_words_explain_the_score() -> None:
    tone = read_tone("Shares fall, no recovery, but profit beats")
    assert [(word.text, word.sign) for word in tone.words] == [
        ("fall", -1),
        ("no … recovery", -1),
        ("profit", 1),
        ("beats", 1),
    ]
    assert tone.score == 0


def test_a_word_has_one_side() -> None:
    assert not POSITIVE & NEGATIVE


def test_tone_of_the_articles(
    session: Session,
    market: FakeSources,
    client: TestClient,
    sign_up: Callable[..., dict[str, str]],
) -> None:
    user = sign_up("sami")
    article = session.scalars(select(NewsArticle).where(NewsArticle.url.endswith("/AAPL"))).one()
    article.title = "Apple jumps on record profit"
    session.commit()
    before = client.get("/api/v1/news?symbol=AAPL", headers=user).json()
    assert {item["tone"] for item in before} == {None}

    count = service.read_new_articles(session)
    assert count == len(session.scalars(select(NewsArticle.id)).all())
    assert service.read_new_articles(session) == 0
    tones = {
        item["title"]: item["tone"]["label"]
        for item in client.get("/api/v1/news?symbol=AAPL", headers=user).json()
    }
    assert tones == {"Apple jumps on record profit": "positive", "Shared story": "neutral"}

    first = client.get("/api/v1/news/tones", headers=user).json()[0]
    assert first == {
        "symbol": "AAPL", "name": "Apple", "positive": 1, "neutral": 1, "negative": 0, "score": 0.5,
    }  # fmt: skip
