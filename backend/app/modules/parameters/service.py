from collections.abc import Sequence
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.modules.parameters.models import SystemParameter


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
