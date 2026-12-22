from datetime import UTC, date, datetime

import pandas as pd
import pytest

from app.modules.market.providers import fred, simulated, yahoo


def test_fred_file_skips_days_without_value() -> None:
    text = "observation_date,DGS10\n2026-12-15,4.10\n2026-12-16,.\n2026-12-17,\n2026-12-18,4.16\n"
    assert fred.parse(text) == {date(2026, 12, 15): 4.10, date(2026, 12, 18): 4.16}
    with pytest.raises(ValueError):
        fred.parse("<html>Service unavailable</html>")


def test_yahoo_prices_leave_out_incomplete_and_current_days() -> None:
    days = pd.to_datetime(["2026-12-16", "2026-12-17", "2026-12-18"])
    frame = pd.DataFrame(
        {
            "Open": [10.0, float("nan"), 12.0],
            "High": [10.5, 11.0, 13.0],
            "Low": [9.5, 10.0, 11.0],
            "Close": [10.6, 10.5, 12.5],
            "Adj Close": [10.1, 10.4, 12.5],
            "Volume": [1000, 0, 5],
        },
        index=days,
    )
    (bar,) = yahoo.parse_bars(frame, before=date(2026, 12, 18))
    assert (bar.day, bar.close, bar.adjusted_close, bar.volume) == (
        date(2026, 12, 16),
        10.6,
        10.1,
        1000,
    )
    assert bar.high == 10.6  # the close was above the published high


def test_yahoo_accounts_are_usable_only_after_publication() -> None:
    period = pd.Timestamp("2025-12-31")
    income = pd.DataFrame({period: {"Total Revenue": 100.0, "Net Income": 20.0}})
    balance = pd.DataFrame({period: {"Total Assets": 300.0, "Total Debt": float("nan")}})
    (accounts,) = yahoo.parse_accounts(income, balance)
    assert accounts.published_at == date(2026, 3, 31)
    assert (accounts.revenue, accounts.total_assets, accounts.total_debt) == (100.0, 300.0, None)


def test_yahoo_news_accepts_only_web_links() -> None:
    content = {
        "title": " Title ",
        "summary": "",
        "pubDate": "2026-12-18T14:30:00Z",
        "canonicalUrl": {"url": "https://example.com/a"},
        "provider": {"displayName": "Agency"},
    }
    article = yahoo.parse_article({"content": content}, "AAPL")
    assert article is not None
    assert (article.title, article.summary, article.source) == ("Title", None, "Agency")
    assert article.published_at == datetime(2026, 12, 18, 14, 30, tzinfo=UTC)
    unsafe = {**content, "canonicalUrl": {"url": "javascript:alert(1)"}}
    assert yahoo.parse_article({"content": unsafe}, "AAPL") is None


def test_simulated_prices_are_repeatable_and_consistent() -> None:
    first = simulated.bars("AAPL", date(2026, 1, 1), date(2026, 12, 1))
    assert first == simulated.bars("AAPL", date(2026, 1, 1), date(2026, 12, 1))
    assert first != simulated.bars("MSFT", date(2026, 1, 1), date(2026, 12, 1))
    for bar in first:
        assert 0 < bar.low <= min(bar.open, bar.close) <= max(bar.open, bar.close) <= bar.high
