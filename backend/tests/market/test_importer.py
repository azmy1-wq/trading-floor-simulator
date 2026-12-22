from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.database import Base
from app.modules.market import importer
from app.modules.market.models import (
    Asset,
    EconomicObservation,
    EconomicSeries,
    Fundamentals,
    PriceBar,
)
from app.modules.news.models import NewsArticle
from tests.market.fake_sources import FakeSources


def count(session: Session, table: type[Base]) -> int:
    return session.scalar(select(func.count()).select_from(table)) or 0


def closes(session: Session, symbol: str) -> list[tuple[object, ...]]:
    query = select(PriceBar.bar_date, PriceBar.close, PriceBar.source).join(
        Asset, Asset.id == PriceBar.asset_id
    )
    rows = session.execute(query.where(Asset.symbol == symbol).order_by(PriceBar.bar_date))
    return [tuple(row) for row in rows]


def test_importing_twice_creates_no_duplicate(session: Session, market: FakeSources) -> None:
    tables = (PriceBar, EconomicObservation, Fundamentals, NewsArticle)
    before = [count(session, table) for table in tables]
    assert all(before)
    importer.run(session, {})
    assert [count(session, table) for table in tables] == before


def test_corrected_prices_replace_the_old_ones(session: Session, market: FakeSources) -> None:
    before = closes(session, "AAPL")
    market.price_shift = 1.0
    importer.run(session, {})
    after = closes(session, "AAPL")
    assert [row[1] - 1 for row in after] == [row[1] for row in before]  # type: ignore[operator]


def test_a_breakdown_keeps_the_real_data(session: Session, market: FakeSources) -> None:
    before = closes(session, "AAPL"), closes(session, "BOND2036")
    articles = count(session, NewsArticle)
    market.online = False
    report = importer.run(session, {})
    assert report["prices"]["AAPL"] == report["economy"]["DGS10"] == "kept"
    assert report["fundamentals"]["AAPL"] == "kept"
    assert (closes(session, "AAPL"), closes(session, "BOND2036")) == before
    assert count(session, NewsArticle) == articles


def test_simulated_data_is_labelled_then_replaced(session: Session, sources: FakeSources) -> None:
    sources.online = False
    importer.run(session, {})
    assert set(session.scalars(select(PriceBar.source))) == {"simulated"}
    assert set(session.scalars(select(EconomicSeries.source))) == {"simulated"}
    assert count(session, NewsArticle) == 0  # news is never invented

    sources.online = True
    importer.run(session, {})
    assert set(session.scalars(select(PriceBar.source))) == {"yahoo", "calculated"}
    assert set(session.scalars(select(EconomicSeries.source))) == {"fred"}
    assert set(session.scalars(select(Fundamentals.source))) == {"yahoo"}


def test_an_article_about_two_assets_is_stored_once(session: Session, market: FakeSources) -> None:
    shared = session.scalars(select(NewsArticle).where(NewsArticle.title == "Shared story")).one()
    assert {"AAPL", "GOLD"} <= {asset.symbol for asset in shared.assets}
