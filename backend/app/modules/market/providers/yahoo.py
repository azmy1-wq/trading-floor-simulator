"""Prices, company accounts and news from Yahoo Finance, through yfinance.

yfinance is unofficial and meant for research and education. Yahoo reserves
its data for personal use, so the data must not be redistributed.
"""

import logging
import math
from datetime import date, datetime, timedelta
from typing import Any

import pandas as pd
import yfinance as yf

from app.modules.market.providers.base import Accounts, Article, Bar

SOURCE = "yahoo"
# Yahoo does not give the publication date. US companies publish their annual
# report within 90 days at most, so figures are used only after that delay.
PUBLICATION_DELAY = timedelta(days=90)

logger = logging.getLogger(__name__)


def _number(value: Any) -> float | None:
    if value is None:
        return None
    number = float(value)
    return number if math.isfinite(number) else None


def parse_bars(frame: pd.DataFrame, before: date) -> list[Bar]:
    """Convert one asset's table. Incomplete days and the current day are left out."""
    bars = []
    for moment, row in frame.iterrows():
        day = pd.Timestamp(str(moment)).date()
        prices = [_number(row.get(name)) for name in ("Open", "High", "Low", "Close")]
        if day >= before or any(price is None or price <= 0 for price in prices):
            continue
        opening, high, low, close = (float(price) for price in prices if price is not None)
        bars.append(
            Bar(
                day=day,
                open=opening,
                # Some sources round each column separately.
                high=max(opening, high, low, close),
                low=min(opening, high, low, close),
                close=close,
                adjusted_close=_number(row.get("Adj Close")) or close,
                volume=_number(row.get("Volume")) or None,
            )
        )
    return bars


def fetch_bars(symbols: list[str], start: date, before: date) -> dict[str, list[Bar]]:
    """Daily prices of several assets. Assets that failed are absent."""
    table = yf.download(
        symbols,
        start=start.isoformat(),
        interval="1d",
        group_by="ticker",
        auto_adjust=False,
        progress=False,
        timeout=20,
    )
    if table is None or table.empty:
        return {}
    found = set(table.columns.get_level_values(0))
    result = {s: parse_bars(table[s], before) for s in symbols if s in found}
    return {symbol: bars for symbol, bars in result.items() if bars}


def parse_accounts(income: pd.DataFrame, balance: pd.DataFrame) -> list[Accounts]:
    def read(table: pd.DataFrame, line: str, period: Any) -> float | None:
        if line in table.index and period in table.columns:
            return _number(table.at[line, period])
        return None

    result = []
    for period in income.columns:
        revenue = read(income, "Total Revenue", period)
        if revenue is None:
            continue
        end = pd.Timestamp(period).date()
        result.append(
            Accounts(
                period_end=end,
                published_at=end + PUBLICATION_DELAY,
                revenue=revenue,
                net_income=read(income, "Net Income", period),
                eps=read(income, "Diluted EPS", period),
                shares=read(income, "Diluted Average Shares", period),
                total_assets=read(balance, "Total Assets", period),
                total_debt=read(balance, "Total Debt", period),
                equity=read(balance, "Stockholders Equity", period),
            )
        )
    return result


def fetch_accounts(symbol: str) -> list[Accounts]:
    ticker = yf.Ticker(symbol)
    return parse_accounts(ticker.income_stmt, ticker.balance_sheet)


def parse_article(item: dict[str, Any], symbol: str) -> Article | None:
    content = item.get("content") or {}
    link = content.get("canonicalUrl") or content.get("clickThroughUrl") or {}
    url, title = link.get("url"), content.get("title")
    moment = content.get("pubDate") or content.get("displayTime")
    # Only web links: the address becomes a link in the interface.
    if not (url and title and moment) or not url.startswith(("https://", "http://")):
        return None
    return Article(
        url=url,
        title=title.strip(),
        summary=(content.get("summary") or "").strip() or None,
        source=(content.get("provider") or {}).get("displayName") or "Yahoo Finance",
        published_at=datetime.fromisoformat(moment.replace("Z", "+00:00")),
        symbols={symbol},
    )


def fetch_news(symbol: str) -> list[Article]:
    articles = (parse_article(item, symbol) for item in yf.Ticker(symbol).get_news(count=10))
    return [article for article in articles if article is not None]
