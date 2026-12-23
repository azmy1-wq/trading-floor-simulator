from collections.abc import Sequence
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import InvalidValueError, NotFoundError
from app.modules.audit import service as audit
from app.modules.parameters.models import SystemParameter
from app.modules.users.models import User

# Every other parameter is a rate or a share, between 0 and 1.
LIMITS = {
    "trading.initial_cash": (Decimal(1), Decimal(1_000_000_000)),
    "trading.max_initial_cash": (Decimal(1_000), Decimal(1_000_000_000)),
    "market.step_seconds": (Decimal(1), Decimal(3600)),
    "market.replay_days": (Decimal(5), Decimal(1000)),
}
SHARE_LIMITS = (Decimal(0), Decimal(1))


def list_parameters(session: Session) -> Sequence[SystemParameter]:
    return session.scalars(select(SystemParameter).order_by(SystemParameter.key)).all()


def get_parameter(session: Session, key: str) -> SystemParameter:
    parameter = session.get(SystemParameter, key)
    if parameter is None:
        raise NotFoundError(f"Unknown parameter: {key}")
    return parameter


def get_decimal(session: Session, key: str) -> Decimal:
    """Read a numeric setting. Trading, risk and stress modules use this."""
    return Decimal(str(get_parameter(session, key).value))


def update_parameter(
    session: Session, actor: User, key: str, value: Decimal, ip: str | None
) -> SystemParameter:
    parameter = get_parameter(session, key)
    low, high = LIMITS.get(key, SHARE_LIMITS)
    if not low <= value <= high:
        raise InvalidValueError(f"The value must be between {low} and {high}.")
    before = parameter.value
    parameter.value = format(value, "f")
    parameter.updated_by = actor.id
    audit.record(
        session,
        "parameter.updated",
        "parameter",
        user_id=actor.id,
        before={key: before},
        after={key: parameter.value},
        ip=ip,
    )
    session.commit()
    session.refresh(parameter)
    return parameter
