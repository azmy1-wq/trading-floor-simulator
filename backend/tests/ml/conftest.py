"""Models trained on three years of simulated prices."""

from collections.abc import Callable
from datetime import date

import pytest
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.modules.market import importer, replay
from app.modules.market.models import MarketClock
from app.modules.ml import service
from tests.market.fake_sources import FakeSources


@pytest.fixture
def history(
    session: Session, sources: FakeSources, offline: None, monkeypatch: pytest.MonkeyPatch
) -> None:
    sources.online = False
    monkeypatch.setattr(importer, "YEARS", 3)
    importer.run(session, {})


@pytest.fixture
def trained(session: Session, history: None) -> Session:
    service.update(session, {})
    return session


@pytest.fixture
def go_to(session: Session) -> Callable[[date], None]:
    """Move the simulated date."""

    def move(day: date) -> None:
        session.execute(update(MarketClock).values(market_date=day, step=0))
        session.expire_all()
        replay.publish(session)
        session.commit()

    return move
