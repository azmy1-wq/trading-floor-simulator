"""A small market imported from a fake provider. No test uses the network."""

from datetime import UTC, date, datetime, timedelta

import httpx
import pytest
from sqlalchemy.orm import Session

from app.modules.market import importer
from app.modules.market.providers import fred, simulated, yahoo
from app.modules.market.providers.base import Accounts, Article, Bar


class FakeSources:
    """Answers in place of Yahoo and FRED. `online` simulates a breakdown."""

    def __init__(self) -> None:
        self.online = True
        self.price_shift = 0.0

    def install(self, patch: pytest.MonkeyPatch) -> None:
        patch.setattr(yahoo, "fetch_bars", self.bars)
        patch.setattr(yahoo, "fetch_accounts", self.accounts)
        patch.setattr(yahoo, "fetch_news", self.news)
        patch.setattr(fred, "fetch_series", self.series)

    def _check(self) -> None:
        if not self.online:
            raise httpx.ConnectError("no network")

    def bars(self, symbols: list[str], start: date, before: date) -> dict[str, list[Bar]]:
        self._check()
        start = before - timedelta(days=60)
        return {
            symbol: [
                Bar(day, 100 + n, 104 + n, 98 + n, 102 + n + self.price_shift, 102 + n, 1000)
                for n, day in enumerate(simulated.weekdays(start, before))
            ]
            for symbol in symbols
        }

    def series(self, _: httpx.Client, code: str, start: date) -> dict[date, float]:
        self._check()
        today = datetime.now(UTC).date()
        return dict.fromkeys(simulated.weekdays(today - timedelta(days=90), today), 4.0)

    def accounts(self, symbol: str) -> list[Accounts]:
        self._check()
        year = datetime.now(UTC).year
        return [
            Accounts(date(y, 12, 31), date(y + 1, 3, 31), revenue=100.0) for y in (year - 2, year)
        ]

    def news(self, symbol: str) -> list[Article]:
        self._check()
        moment = datetime(2026, 12, 1, tzinfo=UTC)
        return [
            Article("https://example.com/shared", "Shared story", None, "Agency", moment),
            Article(f"https://example.com/{symbol}", f"About {symbol}", None, "Agency", moment),
        ]


@pytest.fixture
def sources(monkeypatch: pytest.MonkeyPatch) -> FakeSources:
    fake = FakeSources()
    fake.install(monkeypatch)
    return fake


@pytest.fixture
def market(session: Session, sources: FakeSources) -> FakeSources:
    importer.run(session, {})
    return sources
