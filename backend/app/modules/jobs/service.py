import logging
from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.modules.jobs.models import Job, WorkerHeartbeat

logger = logging.getLogger(__name__)

WORKER = "worker"
HEARTBEAT_LIMIT = timedelta(seconds=30)

Handler = Callable[[Session, dict[str, Any]], dict[str, Any]]


def enqueue(
    session: Session,
    job_type: str,
    *,
    user_id: int | None = None,
    parameters: dict[str, Any] | None = None,
) -> Job:
    """Add a job to the caller's transaction."""
    job = Job(job_type=job_type, user_id=user_id, parameters=parameters or {})
    session.add(job)
    session.flush()
    return job


def is_pending(session: Session, job_type: str) -> bool:
    query = select(Job.id).where(Job.job_type == job_type, Job.status.in_(("queued", "running")))
    return session.scalar(query.limit(1)) is not None


def last_success(session: Session, job_type: str) -> datetime | None:
    return session.scalar(
        select(Job.finished_at)
        .where(Job.job_type == job_type, Job.status == "done")
        .order_by(Job.id.desc())
        .limit(1)
    )


def last_attempt(session: Session, job_type: str) -> datetime | None:
    return session.scalar(select(func.max(Job.created_at)).where(Job.job_type == job_type))


def list_recent(session: Session, job_type: str, limit: int = 10) -> Sequence[Job]:
    query = select(Job).where(Job.job_type == job_type).order_by(Job.id.desc()).limit(limit)
    return session.scalars(query).all()


def run_next(session: Session, handlers: dict[str, Handler]) -> bool:
    """Run the oldest waiting job. False when there is none."""
    job = session.scalar(
        select(Job)
        .where(Job.status == "queued", Job.job_type.in_(handlers))
        .order_by(Job.id)
        .limit(1)
        .with_for_update(skip_locked=True)
    )
    if job is None:
        return False
    job_id, job_type, parameters = job.id, job.job_type, job.parameters
    job.status = "running"
    job.started_at = datetime.now(UTC)
    session.commit()

    values: dict[str, Any]
    try:
        values = {"status": "done", "result": handlers[job_type](session, parameters)}
        session.commit()
    except Exception as error:
        session.rollback()
        logger.exception("Job %s (%s) failed", job_id, job_type)
        values = {"status": "failed", "error": f"{type(error).__name__}: {error}"[:1000]}
    session.execute(
        update(Job).where(Job.id == job_id).values(finished_at=datetime.now(UTC), **values)
    )
    session.commit()
    return True


def fail_interrupted(session: Session) -> None:
    """Jobs still marked as running when the worker starts were cut short."""
    session.execute(
        update(Job)
        .where(Job.status == "running")
        .values(status="failed", error="The worker stopped.", finished_at=datetime.now(UTC))
    )
    session.commit()


def beat(session: Session) -> None:
    now = datetime.now(UTC)
    session.execute(
        insert(WorkerHeartbeat)
        .values(name=WORKER, seen_at=now)
        .on_conflict_do_update(index_elements=["name"], set_={"seen_at": now})
    )
    session.commit()


def worker_is_alive(session: Session) -> bool:
    heartbeat = session.get(WorkerHeartbeat, WORKER)
    return heartbeat is not None and datetime.now(UTC) - heartbeat.seen_at < HEARTBEAT_LIMIT
