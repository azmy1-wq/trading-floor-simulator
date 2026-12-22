"""Job of the worker: download the insurance contracts once, and keep them grouped."""

import logging
from datetime import UTC, datetime, timedelta
from http.client import HTTPException
from typing import Any
from urllib.error import URLError

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.actuarial import risk_data
from app.modules.actuarial.models import RiskData
from app.modules.jobs import service as jobs

JOB_TYPE = "insurance.import"
AGAIN = timedelta(hours=24)

logger = logging.getLogger(__name__)


def latest(session: Session) -> RiskData | None:
    return session.scalar(select(RiskData).order_by(RiskData.id.desc()).limit(1))


def is_due(session: Session, pause: timedelta) -> bool:
    """Once. A failure is tried again after the pause, and invented data after a day."""
    if jobs.is_pending(session, JOB_TYPE):
        return False
    data = latest(session)
    if data is not None and not data.is_synthetic:
        return False
    attempt = jobs.last_attempt(session, JOB_TYPE)
    return attempt is None or datetime.now(UTC) - attempt > (pause if data is None else AGAIN)


def run(session: Session, parameters: dict[str, Any]) -> dict[str, Any]:
    is_synthetic = False
    try:
        policies = risk_data.fetch()
    except (URLError, HTTPException, OSError, ValueError, KeyError) as error:
        logger.warning("OpenML: %r", error)
        if latest(session) is not None:
            return {"source": "kept"}
        policies, is_synthetic = risk_data.simulate(), True
    cells, amounts = risk_data.group(policies)
    count = len(policies.exposure)
    session.add(
        RiskData(
            description="Invented motor insurance contracts"
            if is_synthetic
            else "French motor third-party liability contracts, freMTPL2 (OpenML 41214 and 41215)",
            contracts=count,
            claims=int(cells.claims.sum()),
            is_synthetic=is_synthetic,
            cells=cells.to_json(),
            claim_amounts=amounts.tolist(),
        )
    )
    return {"source": "simulated" if is_synthetic else "openml", "contracts": count}
