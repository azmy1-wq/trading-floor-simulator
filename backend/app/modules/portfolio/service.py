from collections.abc import Sequence
from datetime import UTC, datetime
from decimal import Decimal

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, InvalidValueError, NotFoundError
from app.core.permissions import Permission
from app.modules.audit import service as audit
from app.modules.guide import service as guide
from app.modules.market import replay
from app.modules.market.models import Asset, LatestQuote, MarketClock, PriceBar
from app.modules.parameters.service import get_decimal
from app.modules.portfolio.models import CashMovement, Portfolio, PortfolioSnapshot, Position
from app.modules.portfolio.schemas import (
    PerformancePoint,
    PortfolioRead,
    PortfolioSummary,
    PositionProtection,
    PositionRead,
)
from app.modules.portfolio.valuation import AssetPrice, holdings_value, load_prices, money
from app.modules.users.models import User
from app.modules.users.schemas import CapitalLimits, Onboarding

MAX_PORTFOLIOS = 10
SMALLEST_CAPITAL = Decimal(1_000)


def get_clock(session: Session) -> MarketClock:
    clock = replay.get_clock(session)
    if clock is None:
        raise ConflictError("The market has not opened yet. Wait for the first data import.")
    return clock


def get_portfolio(
    session: Session, user: User, portfolio_id: int, lock: bool = False, *, steady: bool = False
) -> Portfolio:
    """The caller's own portfolio. Someone else's looks like it does not exist.

    With `lock`, two operations on the same portfolio wait for each other. With
    `steady`, a reading waits for them, so that cash and positions always agree.
    """
    portfolio = session.get(
        Portfolio,
        portfolio_id,
        with_for_update=True if lock else {"read": True} if steady else None,
        populate_existing=True,
    )
    if portfolio is None or portfolio.user_id != user.id or portfolio.archived_at is not None:
        raise NotFoundError("Unknown portfolio.")
    return portfolio


def open_positions(session: Session, portfolio: Portfolio) -> Sequence[Position]:
    return (
        session.scalars(
            select(Position)
            .join(Position.asset)
            .where(Position.portfolio_id == portfolio.id, Position.closed_at.is_(None))
            .order_by(Asset.symbol)
            .execution_options(populate_existing=True)
        )
        .unique()
        .all()
    )


def _active_portfolios(session: Session, user: User) -> Sequence[Portfolio]:
    return session.scalars(
        select(Portfolio)
        .where(Portfolio.user_id == user.id, Portfolio.archived_at.is_(None))
        .order_by(Portfolio.id)
    ).all()


def list_portfolios(session: Session, user: User) -> list[PortfolioSummary]:
    portfolios = _active_portfolios(session, user)
    if not portfolios:
        return []
    prices = load_prices(session, get_clock(session).market_date)
    result = []
    for portfolio in portfolios:
        positions = open_positions(session, portfolio)
        value = portfolio.cash_balance + holdings_value(positions, prices)
        result.append(
            PortfolioSummary(
                id=portfolio.id,
                name=portfolio.name,
                purpose=portfolio.purpose,
                total_value=float(value),
                total_return=float(value / portfolio.initial_cash - 1),
            )
        )
    return result


def starting_cash(session: Session) -> Decimal:
    return get_decimal(session, "trading.initial_cash")


def capital_limits(session: Session) -> CapitalLimits:
    largest = get_decimal(session, "trading.max_initial_cash")
    default = starting_cash(session)
    return CapitalLimits(
        smallest=float(min(SMALLEST_CAPITAL, default)),
        largest=float(max(largest, default)),
        default=float(default),
    )


def check_capital(session: Session, amount: Decimal) -> Decimal:
    limits = capital_limits(session)
    if not limits.smallest <= amount <= limits.largest:
        raise InvalidValueError(
            f"The virtual capital must be between ${limits.smallest:,.0f} and "
            f"${limits.largest:,.0f}."
        )
    return amount


def open_portfolio(
    session: Session, user_id: int, name: str, purpose: str, cash: Decimal | None = None
) -> Portfolio:
    """Create a portfolio with its starting cash, in the caller's transaction."""
    clock = get_clock(session)
    if cash is None:
        cash = starting_cash(session)
    portfolio = Portfolio(
        user_id=user_id,
        name=name,
        purpose=purpose,
        initial_cash=cash,
        cash_balance=0,
        valued_on=clock.market_date,
    )
    session.add(portfolio)
    session.flush()
    move_cash(session, portfolio, "deposit", cash, replay.market_time(clock))
    return portfolio


def move_cash(
    session: Session,
    portfolio: Portfolio,
    kind: str,
    amount: Decimal,
    market_time: datetime,
    *,
    transaction_id: int | None = None,
    position_id: int | None = None,
) -> None:
    """The only way to change a balance: every change leaves a line in the ledger."""
    if amount == 0:
        return
    portfolio.cash_balance += amount
    session.add(
        CashMovement(
            portfolio_id=portfolio.id,
            transaction_id=transaction_id,
            position_id=position_id,
            kind=kind,
            amount=amount,
            market_time=market_time,
        )
    )


def create_portfolio(
    session: Session, user: User, name: str, ip: str | None, cash: Decimal | None = None
) -> Portfolio:
    if cash is not None:
        check_capital(session, cash)
    # Locking the account stops two requests from both passing the limit.
    session.get(User, user.id, with_for_update={"of": User})
    # Those of the agent, exercises and challenges do not count.
    personal = [p for p in _active_portfolios(session, user) if p.purpose == "personal"]
    if len(personal) >= MAX_PORTFOLIOS:
        raise ConflictError(f"You can have {MAX_PORTFOLIOS} portfolios at most.")
    portfolio = open_portfolio(
        session, user.id, name, "personal", user.starting_capital if cash is None else cash
    )
    audit.record(
        session,
        "portfolio.created",
        "portfolio",
        user_id=user.id,
        entity_id=portfolio.id,
        after={"name": name, "cash": str(portfolio.initial_cash)},
        ip=ip,
    )
    session.commit()
    return portfolio


def deposit(
    session: Session, user: User, portfolio_id: int, amount: Decimal, ip: str | None
) -> None:
    """Add virtual cash.

    A deposit is not a gain. The capital and the past values grow by the same
    amount, as if the money had been there from the start: profits in dollars
    stay the same, and no day shows a jump.
    """
    portfolio = get_portfolio(session, user, portfolio_id, lock=True)
    if portfolio.purpose != "personal":
        raise ConflictError("Only your own portfolios accept a deposit.")
    largest = Decimal(str(capital_limits(session).largest))
    if portfolio.initial_cash + amount > largest:
        left = max(largest - portfolio.initial_cash, Decimal(0))
        raise InvalidValueError(f"This portfolio can receive ${left:,.2f} more at most.")
    portfolio.initial_cash += amount
    move_cash(session, portfolio, "deposit", amount, replay.market_time(get_clock(session)))
    session.execute(
        update(PortfolioSnapshot)
        .where(PortfolioSnapshot.portfolio_id == portfolio.id)
        .values(
            total_value=PortfolioSnapshot.total_value + amount,
            cash=PortfolioSnapshot.cash + amount,
        )
    )
    audit.record(
        session,
        "portfolio.deposit",
        "portfolio",
        user_id=user.id,
        entity_id=portfolio.id,
        after={"amount": str(amount)},
        ip=ip,
    )
    session.commit()


def rename_portfolio(session: Session, user: User, portfolio_id: int, name: str) -> None:
    get_portfolio(session, user, portfolio_id, lock=True).name = name
    session.commit()


def archive(portfolio: Portfolio) -> None:
    portfolio.archived_at = datetime.now(UTC)


def average_cost(position: Position) -> Decimal | None:
    return position.cost_basis / position.quantity if position.quantity else None


def _to_position(position: Position, price: AssetPrice) -> PositionRead:
    value = price.value(position.quantity)
    cost = average_cost(position)
    return PositionRead(
        id=position.id,
        symbol=price.symbol,
        name=position.asset.name,
        asset_class=price.asset_class,
        quantity=float(position.quantity),
        average_cost=None if cost is None else float(cost),
        price=float(price.price),
        accrued_interest=float(money(position.quantity * price.accrued)),
        value=float(value),
        unrealised_pnl=float(value - position.cost_basis),
        realised_pnl=float(position.realised_pnl),
        stop_loss=None if position.stop_loss is None else float(position.stop_loss),
        take_profit=None if position.take_profit is None else float(position.take_profit),
        opened_at=position.opened_at,
        closed_at=position.closed_at,
    )


def read_portfolio(session: Session, user: User, portfolio_id: int) -> PortfolioRead:
    portfolio = get_portfolio(session, user, portfolio_id, steady=True)
    clock = get_clock(session)
    prices = load_prices(session, clock.market_date)
    opened = open_positions(session, portfolio)
    closed = (
        session.scalars(
            select(Position)
            .where(Position.portfolio_id == portfolio.id, Position.closed_at.is_not(None))
            .order_by(Position.closed_at.desc(), Position.id.desc())
            .limit(100)
        )
        .unique()
        .all()
    )
    holdings = holdings_value(opened, prices)
    value = portfolio.cash_balance + holdings
    unrealised = holdings - sum((p.cost_basis for p in opened), Decimal(0))
    realised = session.scalar(
        select(func.coalesce(func.sum(Position.realised_pnl), 0)).where(
            Position.portfolio_id == portfolio.id
        )
    )
    yesterday = session.scalar(
        select(PortfolioSnapshot.total_value)
        .where(
            PortfolioSnapshot.portfolio_id == portfolio.id,
            PortfolioSnapshot.snapshot_date < clock.market_date,
        )
        .order_by(PortfolioSnapshot.snapshot_date.desc())
        .limit(1)
    )
    return PortfolioRead(
        id=portfolio.id,
        name=portfolio.name,
        purpose=portfolio.purpose,
        initial_cash=float(portfolio.initial_cash),
        cash=float(portfolio.cash_balance),
        total_value=float(value),
        total_pnl=float(value - portfolio.initial_cash),
        total_return=float(value / portfolio.initial_cash - 1),
        day_pnl=float(value - (portfolio.initial_cash if yesterday is None else yesterday)),
        realised_pnl=float(realised or 0),
        unrealised_pnl=float(unrealised),
        open_positions=[_to_position(p, prices[p.asset_id]) for p in opened],
        closed_positions=[_to_position(p, prices[p.asset_id]) for p in closed],
    )


def daily_values(session: Session, portfolio: Portfolio) -> list[tuple[PortfolioSnapshot, float]]:
    """Snapshots in date order, each with its value as a float."""
    rows = session.scalars(
        select(PortfolioSnapshot)
        .where(PortfolioSnapshot.portfolio_id == portfolio.id)
        .order_by(PortfolioSnapshot.snapshot_date)
    )
    return [(row, float(row.total_value)) for row in rows]


def read_performance(session: Session, user: User, portfolio_id: int) -> list[PerformancePoint]:
    portfolio = get_portfolio(session, user, portfolio_id)
    clock = get_clock(session)
    values = daily_values(session, portfolio)
    if not values:
        return []
    benchmark_id = session.scalar(select(Asset.id).where(Asset.symbol == replay.CALENDAR_SYMBOL))
    # Same source as the portfolio's own prices: past closes, then the live price.
    closes = {
        day: float(close)
        for day, close in session.execute(
            select(PriceBar.bar_date, PriceBar.close).where(
                PriceBar.asset_id == benchmark_id,
                PriceBar.bar_date >= values[0][0].snapshot_date,
                PriceBar.bar_date < clock.market_date,
            )
        )
    }
    live = session.scalar(select(LatestQuote.price).where(LatestQuote.asset_id == benchmark_id))
    if live is not None:
        closes[clock.market_date] = float(live)
    start = closes.get(values[0][0].snapshot_date)
    points = []
    for row, value in values:
        close = closes.get(row.snapshot_date)
        points.append(
            PerformancePoint(
                date=row.snapshot_date,
                value=value,
                benchmark=float(portfolio.initial_cash) * close / start
                if close and start
                else None,
            )
        )
    return points


def protect_position(
    session: Session, user: User, portfolio_id: int, position_id: int, data: PositionProtection
) -> None:
    """Set the prices at which the position is sold automatically."""
    portfolio = get_portfolio(session, user, portfolio_id, lock=True)
    position = session.get(Position, position_id, populate_existing=True)
    if position is None or position.portfolio_id != portfolio.id or position.closed_at is not None:
        raise NotFoundError("Unknown position.")
    price = load_prices(session, get_clock(session).market_date)[position.asset_id].price
    if data.stop_loss is not None and data.stop_loss >= price:
        raise InvalidValueError("The stop-loss must be below the current price.")
    if data.take_profit is not None and data.take_profit <= price:
        raise InvalidValueError("The take-profit must be above the current price.")
    position.stop_loss, position.take_profit = data.stop_loss, data.take_profit
    session.commit()


def finish_onboarding(session: Session, user: User, data: Onboarding, ip: str | None) -> User:
    """Save the answers of the first visit, and open the first portfolio.

    Before the first import of prices there is no market, so no portfolio can
    be valued: the capital is kept, and the first portfolio starts with it.
    """
    if user.onboarded_at is not None:
        raise ConflictError("Your account is already set up. Change it from your profile.")
    user.starting_capital = check_capital(session, data.starting_capital)
    user.full_name = data.full_name or None
    user.experience_level = data.experience_level
    user.interests = list(dict.fromkeys(data.interests))
    user.onboarded_at = datetime.now(UTC)
    audit.record(session, "user.onboarded", "user", user_id=user.id, entity_id=user.id, ip=ip)
    can_trade = Permission.TRADING_USE in user.permission_codes
    # The first mission is a purchase. Only beginners are led to it at once.
    guide.begin(
        session,
        user,
        starts=can_trade and data.experience_level == "beginner",
        language=data.language,
        trader=data.trader,
    )
    if can_trade and replay.get_clock(session) and not _active_portfolios(session, user):
        create_portfolio(session, user, "Main portfolio", ip)
    session.commit()
    return user
