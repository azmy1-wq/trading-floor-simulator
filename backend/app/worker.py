"""Background process: plays the market and runs long jobs.

python -m app.worker
"""

import logging
import signal
import socket
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.core.database import get_engine
from app.modules import models  # noqa: F401  (registers every table)
from app.modules.actuarial import importer as insurance
from app.modules.agent import service as agent
from app.modules.challenges import service as challenges
from app.modules.jobs import service as jobs
from app.modules.market import importer, replay
from app.modules.ml import service as ml
from app.modules.orders import service as orders
from app.modules.parameters.service import get_decimal

logger = logging.getLogger("app.worker")

HANDLERS: dict[str, jobs.Handler] = {
    importer.JOB_TYPE: importer.run,
    ml.JOB_TYPE: ml.update,
    insurance.JOB_TYPE: insurance.run,
}
IMPORT_INTERVAL = timedelta(hours=24)
RETRY_INTERVAL = timedelta(minutes=30)
ONLY_ONE_WORKER = 72_001

stop = threading.Event()


def play_market(session: Session) -> float:
    jobs.beat(session)
    seconds = float(get_decimal(session, "market.step_seconds"))
    started = time.monotonic()
    if replay.advance(session):
        orders.process_market(session)
        agent.run_all(session)
    return max(0.0, seconds - (time.monotonic() - started))


def schedule_import(session: Session) -> None:
    """Refresh the data once a day. A failed import is tried again later."""
    if jobs.is_pending(session, importer.JOB_TYPE):
        return
    now = datetime.now(UTC)
    success = jobs.last_success(session, importer.JOB_TYPE)
    attempt = jobs.last_attempt(session, importer.JOB_TYPE)
    if (success is None or now - success > IMPORT_INTERVAL) and (
        attempt is None or now - attempt > RETRY_INTERVAL
    ):
        jobs.enqueue(session, importer.JOB_TYPE)
        session.commit()


def schedule_models(session: Session) -> None:
    """Train missing models, and give them each new import."""
    if ml.update_is_due(session, RETRY_INTERVAL):
        jobs.enqueue(session, ml.JOB_TYPE)
        session.commit()


def schedule_insurance(session: Session) -> None:
    if insurance.is_due(session, RETRY_INTERVAL):
        jobs.enqueue(session, insurance.JOB_TYPE)
        session.commit()


def run_jobs(session: Session) -> float:
    challenges.close_finished(session)
    schedule_import(session)
    schedule_models(session)
    schedule_insurance(session)
    return 0.0 if jobs.run_next(session, HANDLERS) else 2.0


def repeat(task: Callable[[Session], float]) -> None:
    """Call the task until the process stops. It returns the pause, in seconds."""
    while not stop.is_set():
        try:
            with Session(get_engine()) as session:
                pause = task(session)
        except SQLAlchemyError as error:
            logger.warning("Database problem, trying again: %s", error)
            pause = 5.0
        stop.wait(pause)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    for name in (signal.SIGTERM, signal.SIGINT):
        signal.signal(name, lambda *_: stop.set())
    # A download that receives nothing must not block the jobs for ever.
    socket.setdefaulttimeout(60)
    # Two workers would play the market twice as fast.
    with get_engine().connect() as guard:
        guard.execute(text("SELECT pg_advisory_lock(:key)"), {"key": ONLY_ONE_WORKER})
        guard.commit()
        with Session(get_engine()) as session:
            jobs.fail_interrupted(session)
        logger.info("Worker started")
        # Separate threads: the market keeps moving during a long job.
        market = threading.Thread(target=repeat, args=(play_market,), daemon=True)
        market.start()
        repeat(run_jobs)
        market.join(timeout=5)


if __name__ == "__main__":
    main()
