from typing import Any

from sqlalchemy.orm import Session

from app.modules.jobs import service as jobs


def test_a_failed_job_does_not_block_the_next_one(session: Session) -> None:
    def handler(_: Session, parameters: dict[str, Any]) -> dict[str, Any]:
        if parameters["fail"]:
            raise RuntimeError("broken")
        return {"ok": True}

    for fail in (True, False):
        jobs.enqueue(session, "test", parameters={"fail": fail})
    session.commit()
    assert jobs.is_pending(session, "test")
    while jobs.run_next(session, {"test": handler}):
        pass
    second, first = jobs.list_recent(session, "test")
    assert (first.status, first.error) == ("failed", "RuntimeError: broken")
    assert (second.status, second.result) == ("done", {"ok": True})
    assert not jobs.is_pending(session, "test")


def test_interrupted_jobs_are_marked_as_failed(session: Session) -> None:
    job = jobs.enqueue(session, "test")
    job.status = "running"
    session.commit()
    jobs.fail_interrupted(session)
    session.refresh(job)
    assert job.status == "failed"


def test_worker_heartbeat(session: Session) -> None:
    assert not jobs.worker_is_alive(session)
    jobs.beat(session)
    assert jobs.worker_is_alive(session)
