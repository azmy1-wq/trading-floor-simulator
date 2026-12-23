"""What happened to the portfolios of a user, read from the orders and the ledger.

Nothing is written twice: notifications are these same events, and the account
only remembers when they were last opened.
"""

from collections.abc import Sequence
from datetime import UTC, datetime

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.activity.schemas import Activity, Event
from app.modules.market.models import Asset
from app.modules.orders.models import Order, RiskCheck, Transaction
from app.modules.portfolio.models import CashMovement, Portfolio, Position
from app.modules.users.models import User


def _mine(session: Session, user: User, portfolio_id: int | None) -> dict[int, Portfolio]:
    query = select(Portfolio).where(Portfolio.user_id == user.id, Portfolio.archived_at.is_(None))
    if portfolio_id is not None:
        query = query.where(Portfolio.id == portfolio_id)
    return {portfolio.id: portfolio for portfolio in session.scalars(query)}


def _trades(session: Session, ids: Sequence[int], limit: int) -> Sequence[Transaction]:
    query = (
        select(Transaction)
        .join(Transaction.order)
        .where(Order.portfolio_id.in_(ids))
        .order_by(Transaction.executed_at.desc(), Transaction.id.desc())
        .limit(limit)
    )
    return session.scalars(query).unique().all()


def read_activity(
    session: Session, user: User, limit: int, portfolio_id: int | None = None
) -> Activity:
    portfolios = _mine(session, user, portfolio_id)
    ids = list(portfolios)
    seen = user.notifications_seen_at
    events = []
    for trade in _trades(session, ids, limit):
        order = trade.order
        events.append(
            Event(
                id=f"trade-{trade.id}",
                kind="trade",
                portfolio_id=order.portfolio_id,
                portfolio=portfolios[order.portfolio_id].name,
                symbol=order.asset.symbol,
                side=order.side,
                order_type=order.order_type,
                origin=order.origin,
                quantity=float(trade.quantity),
                price=float(trade.price),
                amount=float(trade.amount),
                realised_pnl=None if trade.realised_pnl is None else float(trade.realised_pnl),
                market_time=trade.market_time,
                created_at=trade.executed_at,
                is_new=trade.executed_at > seen,
            )
        )
    refused = session.scalars(
        select(Order)
        .join(RiskCheck, RiskCheck.order_id == Order.id)
        .where(Order.portfolio_id.in_(ids), Order.status == "rejected")
        .order_by(RiskCheck.checked_at.desc(), Order.id.desc())
        .limit(limit)
    ).unique()
    for order in refused:
        check = order.risk_check
        if check is None:
            continue
        events.append(
            Event(
                id=f"order-{order.id}",
                kind="refused",
                portfolio_id=order.portfolio_id,
                portfolio=portfolios[order.portfolio_id].name,
                symbol=order.asset.symbol,
                side=order.side,
                order_type=order.order_type,
                origin=order.origin,
                quantity=float(order.quantity),
                reasons=check.reasons,
                market_time=order.market_time,
                created_at=check.checked_at,
                is_new=check.checked_at > seen,
            )
        )
    cash = session.execute(
        select(CashMovement, Asset.symbol)
        .join(Position, Position.id == CashMovement.position_id, isouter=True)
        .join(Asset, Asset.id == Position.asset_id, isouter=True)
        .where(CashMovement.portfolio_id.in_(ids), CashMovement.kind.in_(["deposit", "coupon"]))
        .order_by(CashMovement.created_at.desc(), CashMovement.id.desc())
        .limit(limit)
    )
    first_deposits = set(
        session.scalars(
            select(func.min(CashMovement.id))
            .where(CashMovement.portfolio_id.in_(ids), CashMovement.kind == "deposit")
            .group_by(CashMovement.portfolio_id)
        )
    )
    for movement, symbol in cash:
        kind = "opened" if movement.id in first_deposits else movement.kind
        events.append(
            Event(
                id=f"cash-{movement.id}",
                kind=kind,
                portfolio_id=movement.portfolio_id,
                portfolio=portfolios[movement.portfolio_id].name,
                symbol=symbol,
                amount=float(movement.amount),
                market_time=movement.market_time,
                created_at=movement.created_at,
                is_new=movement.created_at > seen,
            )
        )
    events.sort(key=lambda event: (event.created_at, event.id), reverse=True)
    return Activity(unread=_count_new(session, ids, seen), events=events[:limit])


def _count_new(session: Session, ids: Sequence[int], seen: datetime) -> int:
    counts = (
        select(func.count())
        .select_from(Transaction)
        .join(Transaction.order)
        .where(Order.portfolio_id.in_(ids), Transaction.executed_at > seen),
        select(func.count())
        .select_from(Order)
        .join(RiskCheck, RiskCheck.order_id == Order.id)
        .where(
            Order.portfolio_id.in_(ids), Order.status == "rejected", RiskCheck.checked_at > seen
        ),
        select(func.count())
        .select_from(CashMovement)
        .where(
            CashMovement.portfolio_id.in_(ids),
            CashMovement.kind.in_(["deposit", "coupon"]),
            CashMovement.created_at > seen,
        ),
    )
    return sum(session.scalar(query) or 0 for query in counts)


def mark_seen(session: Session, user: User) -> None:
    user.notifications_seen_at = datetime.now(UTC)
    session.commit()
