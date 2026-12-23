"""Reading market data, always limited to the date of the simulation."""

from collections import defaultdict
from datetime import date, timedelta

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.modules.audit import service as audit
from app.modules.jobs import service as jobs
from app.modules.jobs.models import Job
from app.modules.market import importer, replay
from app.modules.market.bonds import curve_yield, value_bond
from app.modules.market.models import (
    Asset,
    EconomicObservation,
    EconomicSeries,
    Fundamentals,
    LatestQuote,
    MarketClock,
    PriceBar,
)
from app.modules.market.schemas import (
    AccountsRead,
    AssetDetails,
    AssetStatus,
    BarRead,
    BondRead,
    ClockRead,
    DataStatus,
    JobRead,
    MarketRead,
    ObservationRead,
    QuoteRead,
    SeriesRead,
    TickRead,
)
from app.modules.users.models import User


def _to_clock(clock: MarketClock | None) -> ClockRead | None:
    if clock is None:
        return None
    return ClockRead(market_time=replay.market_time(clock), status=clock.status)


def _to_quote(asset: Asset, quote: LatestQuote) -> QuoteRead:
    change = None
    if quote.previous_close:
        change = float((quote.price / quote.previous_close - 1) * 100)
    return QuoteRead(
        symbol=asset.symbol,
        name=asset.name,
        asset_class=asset.asset_class,
        sector=asset.sector,
        currency=asset.currency,
        unit=asset.unit,
        price=float(quote.price),
        previous_close=None if quote.previous_close is None else float(quote.previous_close),
        change_percent=change,
        day_open=float(quote.day_open),
        day_high=float(quote.day_high),
        day_low=float(quote.day_low),
        is_trading=quote.is_trading,
        source=quote.source,
    )


def read_market(session: Session) -> MarketRead:
    rows = session.execute(
        select(Asset, LatestQuote)
        .join(LatestQuote, LatestQuote.asset_id == Asset.id)
        .where(Asset.is_active)
        .order_by(Asset.symbol)
    ).unique()
    return MarketRead(
        clock=_to_clock(replay.get_clock(session)),
        quotes=[_to_quote(asset, quote) for asset, quote in rows],
    )


def get_active(session: Session, symbol: str) -> tuple[Asset, LatestQuote, MarketClock]:
    asset = session.scalar(select(Asset).where(Asset.symbol == symbol.upper(), Asset.is_active))
    quote = session.get(LatestQuote, asset.id) if asset else None
    clock = replay.get_clock(session)
    if asset is None or quote is None or clock is None:
        raise NotFoundError(f"Unknown asset: {symbol}")
    return asset, quote, clock


def read_bars(session: Session, symbol: str, days: int) -> list[BarRead]:
    """Daily prices. The last one is the current day, still in progress."""
    asset, quote, clock = get_active(session, symbol)
    bars = session.scalars(
        select(PriceBar)
        .where(
            PriceBar.asset_id == asset.id,
            PriceBar.bar_date < clock.market_date,
            PriceBar.bar_date >= clock.market_date - timedelta(days=days),
        )
        .order_by(PriceBar.bar_date)
    )
    result = [
        BarRead(
            date=bar.bar_date,
            open=float(bar.open),
            high=float(bar.high),
            low=float(bar.low),
            close=float(bar.close),
            volume=None if bar.volume is None else float(bar.volume),
        )
        for bar in bars
    ]
    if quote.is_trading:
        result.append(
            BarRead(
                date=clock.market_date,
                open=float(quote.day_open),
                high=float(quote.day_high),
                low=float(quote.day_low),
                close=float(quote.price),
                volume=None,
            )
        )
    return result


def read_intraday(session: Session, symbol: str) -> list[TickRead]:
    """The last session, step by step, as the replay shows it."""
    asset, _, clock = get_active(session, symbol)
    moments = replay.last_session(session, clock)
    prices = replay.session_prices(session, [asset], moments)[asset.id]
    return [
        TickRead(time=moment.time, price=float(price))
        for moment, price in zip(moments, prices, strict=True)
        if price is not None
    ]


def latest_curve(session: Session, on: date) -> dict[float, float]:
    """The last complete yield curve known at a date."""
    names = {code: years for years, code in importer.CURVE.items()}
    rows = session.execute(
        select(EconomicSeries.code, EconomicObservation.value)
        .join(EconomicObservation, EconomicObservation.series_id == EconomicSeries.id)
        .where(EconomicSeries.code.in_(names), EconomicObservation.observed_on <= on)
        .order_by(EconomicSeries.code, EconomicObservation.observed_on.desc())
        .ext(distinct_on(EconomicSeries.code))
    )
    return {names[code]: float(value) for code, value in rows}


def read_details(session: Session, symbol: str) -> AssetDetails:
    asset, quote, clock = get_active(session, symbol)
    accounts = session.scalars(
        select(Fundamentals)
        .where(Fundamentals.asset_id == asset.id, Fundamentals.published_at <= clock.market_date)
        .order_by(Fundamentals.period_end.desc())
    )
    bond = None
    if asset.bond is not None:
        # The yield of the day is known at the close, so the day before is used.
        curve = latest_curve(session, clock.market_date - timedelta(days=1))
        duration = None
        if curve:
            years = (asset.bond.maturity_date - clock.market_date).days / 365.25
            duration = value_bond(
                float(asset.bond.coupon_rate),
                asset.bond.coupon_frequency,
                asset.bond.maturity_date,
                clock.market_date,
                curve_yield(curve, years),
            ).modified_duration
        bond = BondRead(
            issuer=asset.bond.issuer,
            face_value=float(asset.bond.face_value),
            coupon_rate=float(asset.bond.coupon_rate),
            coupon_frequency=asset.bond.coupon_frequency,
            maturity_date=asset.bond.maturity_date,
            modified_duration=duration,
        )
    return AssetDetails(
        quote=_to_quote(asset, quote),
        bond=bond,
        accounts=[AccountsRead.model_validate(item) for item in accounts],
    )


def read_economy(session: Session, days: int) -> list[SeriesRead]:
    clock = replay.get_clock(session)
    if clock is None:
        return []
    values: dict[int, list[ObservationRead]] = defaultdict(list)
    for row in session.scalars(
        select(EconomicObservation)
        .join(EconomicSeries, EconomicSeries.id == EconomicObservation.series_id)
        .where(
            EconomicObservation.observed_on + EconomicSeries.publication_days <= clock.market_date,
            EconomicObservation.observed_on >= clock.market_date - timedelta(days=days),
        )
        .order_by(EconomicObservation.observed_on)
    ):
        values[row.series_id].append(ObservationRead(date=row.observed_on, value=float(row.value)))
    return [
        SeriesRead(
            code=series.code,
            name=series.name,
            unit=series.unit,
            source=series.source,
            observations=values[series.id],
        )
        for series in session.scalars(select(EconomicSeries).order_by(EconomicSeries.id))
    ]


def read_status(session: Session) -> DataStatus:
    days_left, seconds_left = replay.remaining(session)
    summary = {
        row.asset_id: row
        for row in session.execute(
            select(
                PriceBar.asset_id,
                func.count().label("days"),
                func.min(PriceBar.bar_date).label("first"),
                func.max(PriceBar.bar_date).label("last"),
                func.max(PriceBar.source).label("source"),
            ).group_by(PriceBar.asset_id)
        )
    }
    assets = []
    for asset in session.scalars(select(Asset).order_by(Asset.asset_class, Asset.symbol)).unique():
        row = summary.get(asset.id)
        assets.append(
            AssetStatus(
                id=asset.id,
                symbol=asset.symbol,
                name=asset.name,
                asset_class=asset.asset_class,
                is_active=asset.is_active,
                source=row.source if row else None,
                days=row.days if row else 0,
                first_date=row.first if row else None,
                last_date=row.last if row else None,
            )
        )
    return DataStatus(
        clock=_to_clock(replay.get_clock(session)),
        days_left=days_left,
        seconds_left=seconds_left,
        worker_alive=jobs.worker_is_alive(session),
        assets=assets,
        jobs=[JobRead.model_validate(job) for job in jobs.list_recent(session, importer.JOB_TYPE)],
    )


def set_asset_active(
    session: Session, actor: User, asset_id: int, active: bool, ip: str | None
) -> None:
    asset = session.get(Asset, asset_id)
    if asset is None:
        raise NotFoundError("Unknown asset.")
    if asset.symbol == replay.CALENDAR_SYMBOL and not active:
        raise ConflictError(f"{asset.symbol} sets the days of the simulation and must stay active.")
    if asset.is_active == active:
        return
    asset.is_active = active
    audit.record(
        session,
        "asset.updated",
        "asset",
        user_id=actor.id,
        entity_id=asset.id,
        before={"asset": asset.symbol, "active": not active},
        after={"asset": asset.symbol, "active": active},
        ip=ip,
    )
    # A paused market publishes nothing by itself, and the old quote may be out of date.
    replay.publish(session)
    session.commit()


def request_import(session: Session, actor: User, ip: str | None) -> Job:
    if jobs.is_pending(session, importer.JOB_TYPE):
        raise ConflictError("An import is already in progress.")
    job = jobs.enqueue(session, importer.JOB_TYPE, user_id=actor.id)
    audit.record(session, "data.import_requested", "job", user_id=actor.id, entity_id=job.id, ip=ip)
    session.commit()
    return job


def control_replay(session: Session, actor: User, action: str, ip: str | None) -> None:
    before = replay.get_clock(session)
    audit.record(
        session,
        "market.replay_controlled",
        "market",
        user_id=actor.id,
        before={"date": before.market_date.isoformat(), "status": before.status}
        if before
        else None,
        after={"action": action},
        ip=ip,
    )
    if action == "restart":
        replay.restart(session)
    else:
        replay.set_paused(session, action == "pause")
