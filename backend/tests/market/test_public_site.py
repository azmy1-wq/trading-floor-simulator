"""Two settings for a site that is open to the public."""

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.modules.market import importer, replay
from app.modules.market.models import Fundamentals, PriceBar
from app.modules.news.models import NewsArticle
from app.modules.parameters.models import SystemParameter
from tests.market.fake_sources import FakeSources


def test_yahoo_is_never_asked_when_its_data_is_off(
    session: Session, sources: FakeSources, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "yahoo_data", False)
    importer.run(session, {})
    assert "yahoo" not in set(session.scalars(select(PriceBar.source)))
    assert set(session.scalars(select(Fundamentals.source))) == {"simulated"}
    assert session.scalar(select(func.count()).select_from(NewsArticle)) == 0


def test_the_replay_starts_again_by_itself(
    session: Session, market: FakeSources, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(get_settings(), "replay_loop", True)
    session.get_one(SystemParameter, "market.replay_days").value = "5"
    start = replay.restart(session).market_date
    for _ in range(5 * replay.STEPS):
        assert replay.advance(session)
    clock = replay.get_clock(session)
    assert clock is not None
    assert (clock.market_date, clock.step, clock.status) == (start, 0, "running")
