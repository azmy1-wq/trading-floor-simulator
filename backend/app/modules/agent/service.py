import logging
from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.modules.agent import signals, trial
from app.modules.agent.models import Agent, AgentDecision
from app.modules.agent.policy import Choice, Limits, plan
from app.modules.agent.schemas import (
    Action,
    AgentPage,
    AgentRead,
    Check,
    DecisionDetail,
    DecisionPage,
    DecisionRead,
    Judgement,
    OrderResult,
    Record,
    Settings,
    TestCurve,
    TestRead,
)
from app.modules.agent.signals import Book
from app.modules.audit import service as audit
from app.modules.backtests import engine
from app.modules.backtests.schemas import Costs
from app.modules.backtests.service import risk_free_rate
from app.modules.explanations.models import Explanation
from app.modules.market import replay
from app.modules.market.models import MarketClock, PriceBar
from app.modules.orders import service as orders
from app.modules.orders.execution import execution_price
from app.modules.orders.models import Order, Transaction
from app.modules.portfolio import service as portfolios
from app.modules.portfolio.models import Portfolio, Position
from app.modules.portfolio.valuation import AssetPrice, holdings_value, load_prices
from app.modules.predictions import service as predictions
from app.modules.risk import service as risk
from app.modules.users.models import User

logger = logging.getLogger(__name__)

NAME = "Trading agent"
# Market days after which a decision is judged: the horizon of the predictions.
HORIZON = 5
STEP = Decimal("0.0001")


# What the worker does, once per market day.


def run_all(session: Session) -> None:
    """Let each running agent decide, if it has not decided yet today."""
    clock = replay.get_clock(session)
    if clock is None:
        return
    # Keep this moment, even if an administrator restarts the market meanwhile.
    session.expunge(clock)
    today = clock.market_date
    due = session.scalars(
        select(Agent.id)
        .join(Agent.portfolio)
        .where(
            Agent.status == "running",
            Portfolio.archived_at.is_(None),
            Agent.last_day.is_distinct_from(today),
        )
        .order_by(Agent.id)
    ).all()
    if not due:
        return
    book = signals.load(session)
    # Without a usable model, the agents wait. The first predictions wake them up.
    if book is None:
        session.rollback()
        return
    prices = load_prices(session, today)
    for agent_id in due:
        try:
            _run(session, agent_id, book, prices, clock)
            session.commit()
        except Exception:  # one broken agent must not stop the others
            session.rollback()
            logger.exception("Agent %s could not decide", agent_id)


def _limits(session: Session, portfolio: Portfolio) -> Limits:
    limits = risk.get_limits(session, portfolio)
    return Limits(position=float(limits.position), asset_class=float(limits.asset_class))


def _run(
    session: Session,
    agent_id: int,
    book: Book,
    prices: dict[int, AssetPrice],
    clock: MarketClock,
) -> None:
    portfolio_id = session.scalar(select(Agent.portfolio_id).where(Agent.id == agent_id))
    # Same lock as orders and as the stop button.
    portfolio = session.get(Portfolio, portfolio_id, with_for_update=True, populate_existing=True)
    agent = session.get(Agent, agent_id, populate_existing=True)
    if agent is None or portfolio is None or portfolio.archived_at is not None:
        return
    today = clock.market_date
    if agent.status != "running" or agent.last_day == today:
        return
    if agent.last_day is not None and agent.last_day > today:
        # The market went back in time: these decisions are now in the future.
        session.execute(
            delete(AgentDecision).where(
                AgentDecision.agent_id == agent.id, AgentDecision.day >= today
            )
        )
    agent.last_day = today
    settings = Settings.model_validate(agent.settings)
    positions = {p.asset_id: p for p in portfolios.open_positions(session, portfolio)}
    total = portfolio.cash_balance + holdings_value(positions.values(), prices)
    held = {
        asset: float(prices[asset].value(position.quantity) / total)
        for asset, position in positions.items()
    }
    recent = set(
        session.scalars(
            select(Position.asset_id).where(
                Position.portfolio_id == portfolio.id,
                Position.closed_at > replay.market_time(clock) - timedelta(days=trial.PATIENCE),
                Position.closed_at <= replay.market_time(clock),
            )
        )
    )
    views = []
    for asset, history in book.assets.items():
        if not history.days or asset not in prices:
            continue
        view = book.view(
            asset,
            book.calendar[-1],
            just_sold=asset in recent,
            is_trading=prices[asset].is_trading,
            with_news=True,
        )
        if view is not None:
            views.append(view)
    classes = {asset: price.asset_class for asset, price in prices.items()}
    for choice in plan(
        book.regime(-1), views, held, classes, settings, _limits(session, portfolio)
    ):
        order = None
        price = prices[choice.view.asset_id]
        if choice.action == "sell":
            quantity = positions[choice.view.asset_id].quantity
            order = _send(session, portfolio, prices, clock, choice, quantity)
        elif choice.action == "buy":
            quantity = _quantity(session, price, Decimal(str(choice.share)) * total)
            if quantity > 0:
                order = _send(session, portfolio, prices, clock, choice, quantity)
            if order is not None and order.status == "filled":
                _protect(session, portfolio, price, settings)
        _save(session, agent, book, choice, today, order)


def _quantity(session: Session, price: AssetPrice, budget: Decimal) -> Decimal:
    costs = orders.get_costs(session)
    unit = execution_price(price.price, "buy", "market", costs) + price.accrued
    return (budget / (unit * (1 + costs.commission)) // STEP) * STEP


def _send(
    session: Session,
    portfolio: Portfolio,
    prices: dict[int, AssetPrice],
    clock: MarketClock,
    choice: Choice,
    quantity: Decimal,
) -> Order:
    """The same door as a user: the risk check can refuse the order."""
    return orders.submit(
        session,
        portfolio,
        prices,
        clock,
        asset_id=choice.view.asset_id,
        side=choice.action,
        order_type="market",
        quantity=quantity,
        limit=None,
        origin="agent",
        key=uuid4(),
    )


def _protect(session: Session, portfolio: Portfolio, price: AssetPrice, settings: Settings) -> None:
    position = session.scalars(
        select(Position).where(
            Position.portfolio_id == portfolio.id,
            Position.asset_id == price.asset_id,
            Position.closed_at.is_(None),
        )
    ).one()
    level = price.price * Decimal(str(1 - settings.stop_loss))
    position.stop_loss = level.quantize(Decimal("0.000001"))


def _save(
    session: Session, agent: Agent, book: Book, choice: Choice, day: date, order: Order | None
) -> None:
    view = choice.view
    prediction = book.chances[view.asset_id, book.calendar[-1]][2]
    session.add(
        AgentDecision(
            agent_id=agent.id,
            asset_id=view.asset_id,
            prediction_id=prediction,
            order_id=order.id if order else None,
            day=day,
            action=choice.action,
            regime=book.regime(-1),
            strategy=choice.strategy,
            probability=view.probability,
            usual=view.usual,
            checks=[check.model_dump() for check in choice.checks],
        )
    )


# What the user does.


def _find(session: Session, user: User) -> Agent | None:
    return session.scalar(
        select(Agent)
        .join(Agent.portfolio)
        .where(Portfolio.user_id == user.id, Portfolio.archived_at.is_(None))
    )


def _get(session: Session, user: User, lock: bool = False) -> Agent:
    agent = _find(session, user)
    if agent is None:
        raise NotFoundError("You have no agent yet.")
    if lock:
        # Waits for the end of a decision in progress.
        portfolios.get_portfolio(session, user, agent.portfolio_id, lock=True)
        session.refresh(agent)
    return agent


def create(session: Session, user: User, settings: Settings, ip: str | None) -> AgentPage:
    # Locking the account stops two requests from creating two agents.
    session.get(User, user.id, with_for_update={"of": User})
    if _find(session, user) is not None:
        raise ConflictError("You already have an agent.")
    portfolio = portfolios.open_portfolio(session, user.id, NAME, "agent")
    _open(session, user, portfolio, settings, ip)
    return read_page(session, user)


def _open(
    session: Session, user: User, portfolio: Portfolio, settings: Settings, ip: str | None
) -> None:
    agent = Agent(portfolio_id=portfolio.id, status="running", settings=settings.model_dump())
    session.add(agent)
    session.flush()
    _record(session, user, agent, "agent.created", ip, {"settings": agent.settings})
    session.commit()


def _record(
    session: Session,
    user: User,
    agent: Agent,
    action: str,
    ip: str | None,
    after: dict[str, object],
) -> None:
    audit.record(session, action, "agent", user_id=user.id, entity_id=agent.id, after=after, ip=ip)


def change_settings(session: Session, user: User, settings: Settings, ip: str | None) -> AgentPage:
    agent = _get(session, user, lock=True)
    agent.settings = settings.model_dump()
    _record(session, user, agent, "agent.settings_changed", ip, {"settings": agent.settings})
    session.commit()
    return read_page(session, user)


def switch(session: Session, user: User, running: bool, ip: str | None) -> AgentPage:
    """A stopped agent keeps its positions, and their automatic sales stay active."""
    agent = _get(session, user, lock=True)
    status = "running" if running else "stopped"
    if agent.status != status:
        agent.status = status
        _record(session, user, agent, f"agent.{status}", ip, {"status": status})
        session.commit()
    return read_page(session, user)


def restart(session: Session, user: User, ip: str | None) -> AgentPage:
    """A new portfolio with the same settings. The old one and its journal are archived."""
    agent = _get(session, user, lock=True)
    agent.status = "stopped"
    old = portfolios.get_portfolio(session, user, agent.portfolio_id, lock=True)
    new = orders.replace_portfolio(session, old)
    _open(session, user, new, Settings.model_validate(agent.settings), ip)
    return read_page(session, user)


# Reading and judging.


def _results(session: Session, agent: Agent, today: date) -> dict[tuple[int, date], float]:
    """Return of each asset from the opening of a day to the close of the fifth one."""
    start = session.scalar(
        select(func.min(AgentDecision.day)).where(AgentDecision.agent_id == agent.id)
    )
    if start is None:
        return {}
    bars: dict[int, list[tuple[date, float, float]]] = {}
    for asset, day, opening, close in session.execute(
        select(PriceBar.asset_id, PriceBar.bar_date, PriceBar.open, PriceBar.close)
        .where(PriceBar.bar_date >= start, PriceBar.bar_date < today)
        .order_by(PriceBar.asset_id, PriceBar.bar_date)
    ):
        bars.setdefault(asset, []).append((day, float(opening), float(close)))
    return {
        (asset, day): later[2] / opening - 1
        for asset, rows in bars.items()
        for (day, opening, _), later in zip(rows, rows[HORIZON - 1 :], strict=False)
    }


def _judge(results: list[float], sign: int) -> Judgement | None:
    if not results:
        return None
    return Judgement(
        count=len(results),
        average_return=sum(results) / len(results),
        right_share=sum(sign * result > 0 for result in results) / len(results),
    )


def _read_record(session: Session, agent: Agent, today: date) -> Record:
    results = _results(session, agent, today)
    by_action: dict[str, list[float]] = {"buy": [], "sell": [], "hold": []}
    for asset, day, action, status in session.execute(
        select(AgentDecision.asset_id, AgentDecision.day, AgentDecision.action, Order.status)
        .outerjoin(Order, Order.id == AgentDecision.order_id)
        .where(AgentDecision.agent_id == agent.id)
    ):
        if (asset, day) in results:
            # A refused order changed nothing: it counts as a day without action.
            done = action if action == "hold" or status == "filled" else "hold"
            by_action[done].append(results[asset, day])
    everything = [result for items in by_action.values() for result in items]
    ratings, average = session.execute(
        select(func.count(AgentDecision.user_rating), func.avg(AgentDecision.user_rating)).where(
            AgentDecision.agent_id == agent.id
        )
    ).one()
    return Record(
        buy=_judge(by_action["buy"], 1),
        sell=_judge(by_action["sell"], -1),
        everything=sum(everything) / len(everything) if everything else None,
        ratings=ratings,
        average_rating=None if average is None else float(average),
    )


def read_page(session: Session, user: User) -> AgentPage:
    clock = portfolios.get_clock(session)
    current = predictions.current_model(session)
    agent = _find(session, user)
    return AgentPage(
        agent=AgentRead.model_validate(
            {
                "id": agent.id,
                "portfolio_id": agent.portfolio_id,
                "status": agent.status,
                "settings": agent.settings,
                "last_day": agent.last_day,
                "record": _read_record(session, agent, clock.market_date),
            }
        )
        if agent
        else None,
        market=signals.read_market(session, clock.market_date),
        model=predictions.summarise(current[0]) if current else None,
    )


def _to_read(decision: AgentDecision, results: dict[tuple[int, date], float]) -> DecisionRead:
    return DecisionRead.model_validate(
        {
            "id": decision.id,
            "day": decision.day,
            "symbol": decision.asset.symbol,
            "name": decision.asset.name,
            "action": decision.action,
            "regime": decision.regime,
            "strategy": decision.strategy,
            "probability": decision.probability,
            "usual": decision.usual,
            "order_status": decision.order.status if decision.order else None,
            "result": results.get((decision.asset_id, decision.day)),
            "rating": decision.user_rating,
        }
    )


def list_decisions(
    session: Session, user: User, actions: list[Action], offset: int, limit: int
) -> DecisionPage:
    agent = _get(session, user)
    today = portfolios.get_clock(session).market_date
    query = select(AgentDecision).where(AgentDecision.agent_id == agent.id)
    if actions:
        query = query.where(AgentDecision.action.in_(actions))
    total = session.scalar(select(func.count()).select_from(query.subquery())) or 0
    # The most promising asset first in each day.
    ranking = (AgentDecision.probability - AgentDecision.usual).desc()
    rows = session.scalars(
        query.order_by(AgentDecision.day.desc(), ranking, AgentDecision.id)
        .offset(offset)
        .limit(limit)
    ).unique()
    results = _results(session, agent, today)
    return DecisionPage(total=total, items=[_to_read(row, results) for row in rows])


def _get_decision(session: Session, user: User, decision_id: int) -> AgentDecision:
    decision = session.get(AgentDecision, decision_id)
    if decision is None or decision.agent_id != _get(session, user).id:
        raise NotFoundError("Unknown decision.")
    return decision


def read_decision(session: Session, user: User, decision_id: int) -> DecisionDetail:
    decision = _get_decision(session, user, decision_id)
    today = portfolios.get_clock(session).market_date
    why = None
    if decision.prediction_id is not None:
        why = session.scalar(
            select(Explanation).where(Explanation.prediction_id == decision.prediction_id)
        )
    result = None
    if decision.order is not None:
        order, check = decision.order, decision.order.risk_check
        trade = session.scalar(select(Transaction).where(Transaction.order_id == order.id))
        result = OrderResult(
            status=order.status,
            quantity=float(order.quantity),
            price=float(trade.price) if trade else None,
            fees=float(trade.fees) if trade else None,
            risk_decision=check.decision if check else None,
            risk_reasons=check.reasons if check else [],
        )
    agent = _get(session, user)
    base = why.base_value if why else None
    return DecisionDetail(
        **_to_read(decision, _results(session, agent, today)).model_dump(),
        checks=[Check.model_validate(check) for check in decision.checks],
        order=result,
        base_probability=None if base is None else predictions.sigmoid(base),
        steps=predictions.steps(base, why.contributions) if why and base is not None else [],
    )


def rate(session: Session, user: User, decision_id: int, rating: int | None) -> None:
    _get_decision(session, user, decision_id).user_rating = rating
    session.commit()


def test(session: Session, user: User, settings: Settings) -> TestRead:
    """The agent on past prices, against two portfolios that never sell."""
    book = signals.load(session)
    if book is None:
        raise ConflictError("The model is being trained. Try again in a minute.")
    days = trial.test_days(book)
    if len(days) == 0:
        raise ConflictError("There is not enough price history to test the agent.")
    own = orders.get_costs(session)
    costs = Costs(
        commission=float(own.commission),
        half_spread=float(own.half_spread),
        slippage=float(own.slippage),
    )
    cash = float(portfolios.starting_cash(session))
    limits = risk.platform_limits(session)
    run, regimes = trial.play(
        book, settings, Limits(float(limits.position), float(limits.asset_class)), cash, costs
    )
    dates = [book.calendar[position] for position in days]
    rate = risk_free_rate(session, dates[0], dates[-1])
    reference = [
        asset for asset, item in book.assets.items() if item.symbol == replay.CALENDAR_SYMBOL
    ]
    runs = {"agent": run, "equal_parts": trial.keep(book, list(book.assets), cash, costs)}
    if reference:
        runs["market"] = trial.keep(book, reference, cash, costs)
    return TestRead(
        dates=dates,
        initial_cash=cash,
        costs=costs,
        risk_free_rate=rate,
        curves=[
            TestCurve.model_validate(
                {
                    "name": name,
                    "values": [round(value, 2) for value in item.values],
                    "metrics": engine.measure(item, cash, rate),
                }
            )
            for name, item in runs.items()
        ],
        regimes=regimes,
        assets=len(book.assets),
        model=predictions.summarise(book.version),
    )
