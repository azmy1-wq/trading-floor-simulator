"""Download market data and store it. Running it twice changes nothing.

Rules: real data replaces simulated data for the whole asset, and simulated
data never replaces real data.
"""

import logging
from collections import defaultdict
from collections.abc import Iterable
from datetime import UTC, date, datetime
from typing import Any

import httpx
from sqlalchemy import delete, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.modules.market import replay
from app.modules.market.bonds import curve_yield, value_bond
from app.modules.market.models import (
    Asset,
    EconomicObservation,
    EconomicSeries,
    Fundamentals,
    PriceBar,
)
from app.modules.market.providers import fred, simulated, yahoo
from app.modules.market.providers.base import SIMULATED, Accounts, Bar
from app.modules.news import service as news

JOB_TYPE = "market.import"
YEARS = 6
CURVE = {1.0: "DGS1", 2.0: "DGS2", 5.0: "DGS5", 10.0: "DGS10", 30.0: "DGS30"}

logger = logging.getLogger(__name__)


def run(session: Session, parameters: dict[str, Any]) -> dict[str, Any]:
    today = datetime.now(UTC).date()
    start = date(today.year - YEARS, today.month, 1)
    report: dict[str, Any] = {
        "economy": _import_economy(session, start, today),
        "prices": _import_prices(session, start, today),
    }
    _value_bonds(session)
    report["fundamentals"] = _import_fundamentals(session, today)
    report["articles"] = _import_news(session)
    replay.follow_new_data(session)
    return report


def _import_economy(session: Session, start: date, today: date) -> dict[str, str]:
    report = {}
    with httpx.Client(timeout=20, follow_redirects=True) as client:
        for series in session.scalars(select(EconomicSeries).order_by(EconomicSeries.code)).all():
            source = fred.SOURCE
            try:
                values = fred.fetch_series(client, series.code, start)
            except (httpx.HTTPError, ValueError) as error:
                logger.warning("FRED %s: %s", series.code, error)
                values = {}
            if not values:
                if series.source == fred.SOURCE:
                    report[series.code] = "kept"
                    continue
                source = SIMULATED
                values = simulated.series(series.code, start, today)
            if series.source != source:
                session.execute(
                    delete(EconomicObservation).where(EconomicObservation.series_id == series.id)
                )
                series.source = source
            statement = insert(EconomicObservation).values(
                [{"series_id": series.id, "observed_on": d, "value": v} for d, v in values.items()]
            )
            session.execute(
                statement.on_conflict_do_update(
                    index_elements=["series_id", "observed_on"],
                    set_={"value": statement.excluded.value},
                )
            )
            session.commit()
            report[series.code] = source
    return report


def store_bars(session: Session, asset: Asset, bars: Iterable[Bar], source: str) -> None:
    bars = list(bars)
    # Days before the new ones may date from before a share split: another scale.
    outdated = or_(PriceBar.source != source, PriceBar.bar_date < min(bar.day for bar in bars))
    session.execute(delete(PriceBar).where(PriceBar.asset_id == asset.id, outdated))
    rows = [
        {
            "asset_id": asset.id,
            "bar_date": bar.day,
            "open": bar.open,
            "high": bar.high,
            "low": bar.low,
            "close": bar.close,
            "adjusted_close": bar.adjusted_close,
            "volume": bar.volume,
            "source": source,
        }
        for bar in bars
    ]
    for index in range(0, len(rows), 2000):
        statement = insert(PriceBar).values(rows[index : index + 2000])
        columns = ("open", "high", "low", "close", "adjusted_close", "volume")
        session.execute(
            statement.on_conflict_do_update(
                index_elements=["asset_id", "bar_date"],
                set_={name: statement.excluded[name] for name in columns},
            )
        )
    session.commit()


def _has_real_bars(session: Session, asset: Asset) -> bool:
    query = select(PriceBar.source).where(PriceBar.asset_id == asset.id).limit(1)
    return session.scalar(query) not in (None, SIMULATED)


def _import_prices(session: Session, start: date, today: date) -> dict[str, str]:
    assets = session.scalars(select(Asset).where(Asset.provider_symbol.is_not(None))).all()
    names = {asset.provider_symbol: asset for asset in assets if asset.provider_symbol}
    downloaded: dict[str, list[Bar]] = {}
    try:
        if get_settings().yahoo_data:
            downloaded = yahoo.fetch_bars(list(names), start, today)
    except Exception as error:  # the library lets many kinds of errors through
        logger.warning("Yahoo prices: %s", error)
    report = {}
    for name, asset in names.items():
        if name in downloaded:
            store_bars(session, asset, downloaded[name], yahoo.SOURCE)
            report[asset.symbol] = yahoo.SOURCE
        elif _has_real_bars(session, asset):
            report[asset.symbol] = "kept"
        else:
            store_bars(session, asset, simulated.bars(asset.symbol, start, today), SIMULATED)
            report[asset.symbol] = SIMULATED
    return report


def _value_bonds(session: Session) -> None:
    """Calculate the daily price of each bond from the yield curve of that day."""
    curves: dict[date, dict[float, float]] = defaultdict(dict)
    sources = set()
    for years, code in CURVE.items():
        rows = session.execute(
            select(
                EconomicSeries.source, EconomicObservation.observed_on, EconomicObservation.value
            )
            .join(EconomicObservation, EconomicObservation.series_id == EconomicSeries.id)
            .where(EconomicSeries.code == code)
        )
        for source, day, value in rows:
            curves[day][years] = float(value)
            sources.add(source)
    source = SIMULATED if SIMULATED in sources else "calculated"
    for asset in session.scalars(select(Asset).where(Asset.asset_class == "bond")).unique():
        if asset.bond is None:
            continue
        bars: list[Bar] = []
        for day in sorted(curves):
            if len(curves[day]) < len(CURVE):
                continue
            years = (asset.bond.maturity_date - day).days / 365.25
            price = value_bond(
                float(asset.bond.coupon_rate),
                asset.bond.coupon_frequency,
                asset.bond.maturity_date,
                day,
                curve_yield(curves[day], years),
            ).clean_price
            opening = bars[-1].close if bars else price
            high, low = max(opening, price), min(opening, price)
            bars.append(Bar(day, opening, high, low, price, price))
        if bars:
            store_bars(session, asset, bars, source)


def _store_accounts(session: Session, asset: Asset, items: list[Accounts], source: str) -> None:
    session.execute(delete(Fundamentals).where(Fundamentals.asset_id == asset.id))
    session.add_all(
        Fundamentals(asset_id=asset.id, period_type="annual", source=source, **vars(item))
        for item in items
    )
    session.commit()


def _import_fundamentals(session: Session, today: date) -> dict[str, str]:
    report = {}
    query = select(Asset).where(Asset.asset_class == "stock", Asset.sector != "Fund")
    for asset in session.scalars(query).unique().all():
        items: list[Accounts] = []
        try:
            if get_settings().yahoo_data:
                items = yahoo.fetch_accounts(asset.provider_symbol or asset.symbol)
        except Exception as error:  # see _import_prices
            logger.warning("Yahoo accounts %s: %s", asset.symbol, error)
        known = session.scalar(
            select(Fundamentals.source).where(Fundamentals.asset_id == asset.id).limit(1)
        )
        if items:
            _store_accounts(session, asset, items, yahoo.SOURCE)
            report[asset.symbol] = yahoo.SOURCE
        elif known == yahoo.SOURCE:
            report[asset.symbol] = "kept"
        else:
            _store_accounts(session, asset, simulated.accounts(asset.symbol, today), SIMULATED)
            report[asset.symbol] = SIMULATED
    return report


def _import_news(session: Session) -> int:
    """No news is invented: without network, the list stays as it is."""
    if not get_settings().yahoo_data:
        return 0
    added = 0
    query = select(Asset).where(Asset.provider_symbol.is_not(None), Asset.is_active)
    for asset in session.scalars(query).unique().all():
        try:
            articles = yahoo.fetch_news(asset.provider_symbol or asset.symbol)
        except Exception as error:  # see _import_prices
            logger.warning("Yahoo news %s: %s", asset.symbol, error)
            continue
        added += news.store_articles(session, asset, articles)
    return added
