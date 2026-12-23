"""Orders, from the request to the ledger.

Every operation first locks the portfolio. Two orders sent together are then
processed one after the other, and cannot spend the same money.
"""

import logging
from datetime import date, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.modules.audit import service as audit
from app.modules.market import replay
from app.modules.market.bonds import remaining_coupons
from app.modules.market.models import Asset, MarketClock
from app.modules.orders.execution import (
    Costs,
    Fill,
    execution_price,
    limit_is_reached,
    make_fill,
    released_cost,
    triggered_protection,
)
from app.modules.orders.models import Order, RiskCheck, Transaction
from app.modules.orders.schemas import (
    OrderCreate,
    OrderPreview,
    OrderRead,
    OrderRequest,
    TransactionPage,
    TransactionRead,
)
from app.modules.parameters.service import get_decimal
from app.modules.portfolio import service as portfolios
from app.modules.portfolio.models import Portfolio, PortfolioSnapshot, Position
from app.modules.portfolio.valuation import AssetPrice, holdings_value, load_prices, money
from app.modules.risk import service as risk
from app.modules.risk.service import Assessment
from app.modules.users.models import User

logger = logging.getLogger(__name__)

Prices = dict[int, AssetPrice]
SMALLEST_PURCHASE = Decimal(1)


def get_costs(session: Session) -> Costs:
    return Costs(
        commission=get_decimal(session, "trading.commission_rate"),
        half_spread=get_decimal(session, "trading.half_spread_rate"),
        slippage=get_decimal(session, "trading.slippage_rate"),
    )


def _find_asset(session: Session, data: OrderRequest, prices: Prices) -> Asset:
    asset = session.scalar(select(Asset).where(Asset.symbol == data.symbol.upper()))
    # A hidden asset can still be sold, so that nobody is stuck with it.
    unavailable = data.side == "buy" and asset is not None and not asset.is_active
    if asset is None or asset.id not in prices or unavailable:
        raise NotFoundError(f"Unknown asset: {data.symbol}")
    return asset


def _leave_to_agent(portfolio: Portfolio, side: str) -> None:
    """Purchases by the user would hide the results of the agent. Sales stay possible."""
    if portfolio.purpose == "agent" and side == "buy":
        raise ConflictError("Only the agent buys in this portfolio. You can sell its positions.")


def _evaluate(
    session: Session, portfolio: Portfolio, prices: Prices, asset_id: int, side: str, fill: Fill
) -> tuple[Assessment, Decimal]:
    """Risk check, and the cash left after the trade."""
    held = {p.asset_id: p.quantity for p in portfolios.open_positions(session, portfolio)}
    if side == "sell":
        # A sale can only lower the risk, so no limit applies.
        result = Assessment()
        owned = held.get(asset_id, Decimal(0))
        if fill.quantity > owned:
            result.reject(f"You hold {owned.normalize():f} and cannot sell more.")
        return result, portfolio.cash_balance + fill.amount - fill.fees
    cash = portfolio.cash_balance - fill.amount - fill.fees
    if fill.amount < SMALLEST_PURCHASE:
        result = Assessment()
        result.reject(f"The smallest purchase is {SMALLEST_PURCHASE} USD.")
        return result, cash
    held[asset_id] = held.get(asset_id, Decimal(0)) + fill.quantity
    return risk.assess(session, portfolio, held, cash, prices, asset_id), cash


def _planned_fill(
    session: Session,
    price: AssetPrice,
    side: str,
    order_type: str,
    quantity: Decimal,
    limit: Decimal | None,
) -> tuple[Fill, bool]:
    """The trade at current prices, and whether it can happen now.

    A limit order that must wait is evaluated at its limit price.
    """
    costs = get_costs(session)
    if limit is not None and not (
        price.is_trading and limit_is_reached(limit, side, price.price, costs)
    ):
        return make_fill(quantity, limit, price, costs), False
    if not price.is_trading:
        raise ConflictError(f"{price.symbol} is not traded today. Use a limit order, or wait.")
    traded_at = execution_price(price.price, side, order_type, costs)
    return make_fill(quantity, traded_at, price, costs), True


def preview_order(
    session: Session, user: User, portfolio_id: int, data: OrderRequest
) -> OrderPreview:
    portfolio = portfolios.get_portfolio(session, user, portfolio_id)
    prices = load_prices(session, portfolios.get_clock(session).market_date)
    asset = _find_asset(session, data, prices)
    _leave_to_agent(portfolio, data.side)
    fill, now = _planned_fill(
        session, prices[asset.id], data.side, data.order_type, data.quantity, data.limit_price
    )
    result, cash = _evaluate(session, portfolio, prices, asset.id, data.side, fill)
    return OrderPreview(
        waiting=not now,
        price=float(fill.price),
        amount=float(fill.amount),
        accrued_interest=float(fill.accrued_interest),
        fees=float(fill.fees),
        cash_after=float(cash),
        decision=result.decision,
        reasons=result.reasons,
        position_share=_optional(result.position_share),
        class_share=_optional(result.class_share),
        var_share=_optional(result.var_share),
    )


def place_order(
    session: Session, user: User, portfolio_id: int, data: OrderCreate, ip: str | None
) -> OrderRead:
    portfolio = portfolios.get_portfolio(session, user, portfolio_id, lock=True)
    known = _find_by_key(session, data.idempotency_key)
    if known is not None:
        if known.portfolio_id != portfolio.id:
            raise ConflictError("This order was already sent for another portfolio.")
        return to_read(known)
    clock = portfolios.get_clock(session)
    prices = load_prices(session, clock.market_date)
    asset = _find_asset(session, data, prices)
    _leave_to_agent(portfolio, data.side)
    order = submit(
        session,
        portfolio,
        prices,
        clock,
        asset_id=asset.id,
        side=data.side,
        order_type=data.order_type,
        quantity=data.quantity,
        limit=data.limit_price,
        origin="user",
        key=data.idempotency_key,
    )
    audit.record(
        session,
        "order.placed",
        "order",
        user_id=user.id,
        entity_id=order.id,
        after={
            "order": f"{data.side} {data.quantity} {asset.symbol} ({data.order_type})",
            "status": order.status,
        },
        ip=ip,
    )
    session.commit()
    session.refresh(order)
    return to_read(order)


def _find_by_key(session: Session, key: UUID) -> Order | None:
    return session.scalars(select(Order).where(Order.idempotency_key == key)).unique().first()


def submit(
    session: Session,
    portfolio: Portfolio,
    prices: Prices,
    clock: MarketClock,
    *,
    asset_id: int,
    side: str,
    order_type: str,
    quantity: Decimal,
    limit: Decimal | None,
    origin: str,
    key: UUID,
) -> Order:
    """Check an order, then execute it, keep it waiting or refuse it.

    The portfolio must be locked. The caller commits.
    """
    fill, now = _planned_fill(session, prices[asset_id], side, order_type, quantity, limit)
    result, _ = _evaluate(session, portfolio, prices, asset_id, side, fill)
    order = Order(
        portfolio_id=portfolio.id,
        asset_id=asset_id,
        side=side,
        order_type=order_type,
        quantity=quantity,
        trigger_price=limit,
        status="pending",
        origin=origin,
        idempotency_key=key,
        market_time=replay.market_time(clock),
    )
    session.add(order)
    session.flush()
    _save_check(session, order, result)
    if result.decision == "reject":
        order.status = "rejected"
    elif now:
        _execute(session, portfolio, order, fill, clock)
    return order


def _save_check(session: Session, order: Order, result: Assessment) -> None:
    values = {
        "decision": result.decision,
        "reasons": result.reasons,
        "position_share": result.position_share,
        "class_share": result.class_share,
        "var_share": result.var_share,
    }
    session.execute(
        insert(RiskCheck)
        .values(order_id=order.id, **values)
        .on_conflict_do_update(
            index_elements=["order_id"], set_={**values, "checked_at": func.now()}
        )
    )


def _execute(
    session: Session, portfolio: Portfolio, order: Order, fill: Fill, clock: MarketClock
) -> None:
    """Write the trade: position, transaction and ledger together."""
    now = replay.market_time(clock)
    position = session.scalars(
        select(Position).where(
            Position.portfolio_id == portfolio.id,
            Position.asset_id == order.asset_id,
            Position.closed_at.is_(None),
        )
    ).first()
    profit: Decimal | None = None
    if order.side == "buy":
        if position is None:
            position = Position(
                portfolio_id=portfolio.id,
                asset_id=order.asset_id,
                quantity=Decimal(0),
                cost_basis=Decimal(0),
                realised_pnl=Decimal(0),
                opened_at=now,
            )
            session.add(position)
        position.quantity += fill.quantity
        position.cost_basis += fill.amount + fill.fees
    else:
        if position is None or position.quantity < fill.quantity:
            raise ConflictError("The position changed. Try again.")
        cost = released_cost(position.cost_basis, position.quantity, fill.quantity)
        profit = fill.amount - fill.fees - cost
        position.quantity -= fill.quantity
        position.cost_basis -= cost
        position.realised_pnl += profit
        if position.quantity == 0:
            position.closed_at = now
    order.status = "filled"
    session.flush()
    transaction = Transaction(
        order_id=order.id,
        position_id=position.id,
        quantity=fill.quantity,
        price=fill.price,
        amount=fill.amount,
        accrued_interest=fill.accrued_interest,
        fees=fill.fees,
        realised_pnl=profit,
        market_time=now,
    )
    session.add(transaction)
    session.flush()
    kind, amount = ("purchase", -fill.amount) if order.side == "buy" else ("sale", fill.amount)
    for name, value in ((kind, amount), ("fee", -fill.fees)):
        portfolios.move_cash(
            session,
            portfolio,
            name,
            value,
            now,
            transaction_id=transaction.id,
            position_id=position.id,
        )
    session.flush()


def cancel_order(session: Session, user: User, portfolio_id: int, order_id: int) -> None:
    portfolio = portfolios.get_portfolio(session, user, portfolio_id, lock=True)
    order = session.get(Order, order_id, populate_existing=True)
    if order is None or order.portfolio_id != portfolio.id:
        raise NotFoundError("Unknown order.")
    if order.status != "pending":
        raise ConflictError("Only a waiting order can be cancelled.")
    order.status = "cancelled"
    session.commit()


def close_portfolio(session: Session, old: Portfolio) -> None:
    """Archive a locked portfolio and cancel its waiting orders, without committing."""
    session.execute(
        update(Order)
        .where(Order.portfolio_id == old.id, Order.status == "pending")
        .values(status="cancelled")
    )
    portfolios.archive(old)


def replace_portfolio(session: Session, old: Portfolio) -> Portfolio:
    """Archive a locked portfolio and open a new one, in the caller's transaction."""
    close_portfolio(session, old)
    cash = old.initial_cash if old.purpose == "personal" else None
    return portfolios.open_portfolio(session, old.user_id, old.name, old.purpose, cash)


def reset_portfolio(session: Session, user: User, portfolio_id: int, ip: str | None) -> Portfolio:
    """Start again with new cash. The old portfolio is archived, never erased."""
    old = portfolios.get_portfolio(session, user, portfolio_id, lock=True)
    if old.purpose == "agent":
        raise ConflictError("Start this portfolio again from the page of the agent.")
    if old.purpose == "challenge":
        raise ConflictError("A challenge gives everybody one start only.")
    if old.purpose == "exercise":
        raise ConflictError("Start this exercise again from its course.")
    new = replace_portfolio(session, old)
    audit.record(
        session,
        "portfolio.reset",
        "portfolio",
        user_id=user.id,
        entity_id=new.id,
        before={"portfolio": old.id, "cash": str(old.cash_balance)},
        after={"portfolio": new.id, "cash": str(new.cash_balance)},
        ip=ip,
    )
    session.commit()
    return new


# What the worker does after each market step.


def process_market(session: Session) -> None:
    """Pay coupons, fill waiting orders, apply protections and record values."""
    clock = replay.get_clock(session)
    if clock is None:
        return
    # Keep this moment, even if an administrator restarts the market meanwhile.
    session.expunge(clock)
    prices = load_prices(session, clock.market_date)
    ids = session.scalars(
        select(Portfolio.id).where(Portfolio.archived_at.is_(None)).order_by(Portfolio.id)
    ).all()
    for portfolio_id in ids:
        try:
            _process_portfolio(session, portfolio_id, prices, clock)
            session.commit()
        except Exception:  # one broken portfolio must not stop the others
            session.rollback()
            logger.exception("Portfolio %s could not be processed", portfolio_id)


def _process_portfolio(
    session: Session, portfolio_id: int, prices: Prices, clock: MarketClock
) -> None:
    portfolio = session.get(Portfolio, portfolio_id, with_for_update=True, populate_existing=True)
    if portfolio is None or portfolio.archived_at is not None:
        return
    today = clock.market_date
    if today < portfolio.valued_on:
        # The market went back in time: the recorded days are now in the future.
        session.execute(
            delete(PortfolioSnapshot).where(PortfolioSnapshot.portfolio_id == portfolio.id)
        )
    elif today > portfolio.valued_on:
        _pay_coupons(session, portfolio, clock)
    portfolio.valued_on = today
    _apply_protections(session, portfolio, prices, clock)
    _fill_waiting_orders(session, portfolio, prices, clock)
    _record_value(session, portfolio, prices, today)


def _pay_coupons(session: Session, portfolio: Portfolio, clock: MarketClock) -> None:
    for position in portfolios.open_positions(session, portfolio):
        bond = position.asset.bond
        if bond is None:
            continue
        dates = (portfolio.valued_on, clock.market_date)
        before, after = (
            remaining_coupons(bond.coupon_frequency, bond.maturity_date, day) for day in dates
        )
        coupon = 100 * bond.coupon_rate / bond.coupon_frequency
        amount = money(position.quantity * coupon * (before - after))
        position.realised_pnl += amount
        portfolios.move_cash(
            session,
            portfolio,
            "coupon",
            amount,
            replay.market_time(clock),
            position_id=position.id,
        )


def _apply_protections(
    session: Session, portfolio: Portfolio, prices: Prices, clock: MarketClock
) -> None:
    costs = get_costs(session)
    for position in portfolios.open_positions(session, portfolio):
        price = prices[position.asset_id]
        reached = triggered_protection(price.price, position.stop_loss, position.take_profit)
        if reached is None or not price.is_trading:
            continue
        order_type, trigger = reached
        order = Order(
            portfolio_id=portfolio.id,
            asset_id=position.asset_id,
            side="sell",
            order_type=order_type,
            quantity=position.quantity,
            trigger_price=trigger,
            status="pending",
            origin="system",
            idempotency_key=uuid4(),
            market_time=replay.market_time(clock),
        )
        session.add(order)
        session.flush()
        # The sale happens at the current price, which can be worse than the trigger.
        sold_at = execution_price(price.price, "sell", order_type, costs)
        fill = make_fill(position.quantity, sold_at, price, costs)
        _execute(session, portfolio, order, fill, clock)


def _fill_waiting_orders(
    session: Session, portfolio: Portfolio, prices: Prices, clock: MarketClock
) -> None:
    waiting = session.scalars(
        select(Order)
        .where(Order.portfolio_id == portfolio.id, Order.status == "pending")
        .order_by(Order.id)
    ).unique()
    for order in waiting.all():
        price = prices[order.asset_id]
        fill, now = _planned_fill(
            session, price, order.side, order.order_type, order.quantity, order.trigger_price
        )
        if not now:
            continue
        result, _ = _evaluate(session, portfolio, prices, order.asset_id, order.side, fill)
        if order.side == "buy" and not price.is_active:
            result.reject(f"{price.symbol} is no longer available.")
        _save_check(session, order, result)
        if result.decision == "reject":
            order.status = "rejected"
        else:
            _execute(session, portfolio, order, fill, clock)


def _record_value(session: Session, portfolio: Portfolio, prices: Prices, today: date) -> None:
    holdings = holdings_value(portfolios.open_positions(session, portfolio), prices)
    values = {"total_value": portfolio.cash_balance + holdings, "cash": portfolio.cash_balance}
    session.execute(
        insert(PortfolioSnapshot)
        .values(portfolio_id=portfolio.id, snapshot_date=today, **values)
        .on_conflict_do_update(index_elements=["portfolio_id", "snapshot_date"], set_=values)
    )


# Reading


def _optional(value: Decimal | None) -> float | None:
    return None if value is None else float(value)


def to_read(order: Order) -> OrderRead:
    check = order.risk_check
    return OrderRead(
        id=order.id,
        symbol=order.asset.symbol,
        side=order.side,
        order_type=order.order_type,
        quantity=float(order.quantity),
        trigger_price=_optional(order.trigger_price),
        status=order.status,
        origin=order.origin,
        decision=check.decision if check else None,
        reasons=check.reasons if check else [],
        market_time=order.market_time,
    )


def list_orders(session: Session, user: User, portfolio_id: int, limit: int) -> list[OrderRead]:
    portfolio = portfolios.get_portfolio(session, user, portfolio_id)
    orders = session.scalars(
        select(Order)
        .where(Order.portfolio_id == portfolio.id)
        .order_by(Order.id.desc())
        .limit(limit)
    )
    return [to_read(order) for order in orders.unique()]


def list_transactions(
    session: Session,
    user: User,
    portfolio_id: int,
    *,
    symbol: str | None,
    side: str | None,
    start: date | None,
    end: date | None,
    offset: int,
    limit: int,
) -> TransactionPage:
    portfolio = portfolios.get_portfolio(session, user, portfolio_id)
    query = (
        select(Transaction)
        .join(Transaction.order)
        .join(Order.asset)
        .where(Order.portfolio_id == portfolio.id)
    )
    if symbol:
        query = query.where(Asset.symbol == symbol.upper())
    if side:
        query = query.where(Order.side == side)
    if start:
        query = query.where(Transaction.market_time >= start)
    if end:
        query = query.where(Transaction.market_time < end + timedelta(days=1))
    total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
    rows = session.scalars(query.order_by(Transaction.id.desc()).offset(offset).limit(limit))
    return TransactionPage(
        total=total,
        items=[
            TransactionRead(
                id=row.id,
                symbol=row.order.asset.symbol,
                side=row.order.side,
                order_type=row.order.order_type,
                quantity=float(row.quantity),
                price=float(row.price),
                amount=float(row.amount),
                accrued_interest=float(row.accrued_interest),
                fees=float(row.fees),
                realised_pnl=_optional(row.realised_pnl),
                market_time=row.market_time,
            )
            for row in rows.unique()
        ],
    )
