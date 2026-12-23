from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLog
from app.modules.jobs import service as jobs
from app.modules.jobs.models import Job
from app.modules.market import importer, replay
from app.modules.market.models import Asset, MarketClock, PriceBar
from app.modules.ml import registry, service
from app.modules.ml.models import Dataset, ModelVersion
from app.modules.predictions.models import Anomaly, Prediction

SignUp = Callable[..., dict[str, str]]
GoTo = Callable[[date], None]
API = "/api/v1"
PAUSE = timedelta(minutes=30)


def replayed_days(session: Session) -> list[date]:
    start = session.scalars(select(MarketClock.market_date)).one()
    spy = select(Asset.id).where(Asset.symbol == "SPY").scalar_subquery()
    query = select(PriceBar.bar_date).where(PriceBar.asset_id == spy, PriceBar.bar_date >= start)
    return list(session.scalars(query.order_by(PriceBar.bar_date)))


def test_first_update(trained: Session, client: TestClient, sign_up: SignUp) -> None:
    answer = client.get(f"{API}/models", headers=sign_up("sami")).json()
    trend, anomaly, tone, bad_loans = answer["models"]
    first_day = trained.scalars(select(MarketClock.market_date)).one()
    for model in (trend, anomaly):
        assert model["versions"][0]["status"] == "active"
        assert model["versions"][0]["trained_until"] == first_day.isoformat()
        assert model["versions"][0]["dataset"]["is_synthetic"] is True
        assert date.fromisoformat(model["versions"][0]["dataset"]["last_day"]) < first_day
    assert set(trend["versions"][0]["metrics"]["scores"]) == {
        "always_same", "logistic_regression", "gradient_boosting",
    }  # fmt: skip
    sizes = [item["size"] for item in trend["importance"]]
    assert sizes == sorted(sizes, reverse=True)
    assert len(tone["versions"]) == 1
    assert bad_loans["versions"][0]["dataset"]["is_synthetic"] is True
    # Nothing to add the second time.
    again = service.update(trained, {})
    assert again == {"trained": [], "predictions": 0, "anomalies": 0, "articles": 0}


def test_predictions_follow_the_simulated_date(
    trained: Session, client: TestClient, sign_up: SignUp, go_to: GoTo
) -> None:
    user = sign_up("sami")
    days = replayed_days(trained)
    first = client.get(f"{API}/predictions", headers=user).json()
    assert first["record"] is None
    assert {item["as_of"] for item in first["predictions"]} < {
        (days[0] - timedelta(days=n)).isoformat() for n in range(1, 5)
    }
    assert "BOND2030" not in {item["symbol"] for item in first["predictions"]}

    go_to(days[10])
    detail = client.get(f"{API}/predictions/aapl", headers=user).json()
    assert detail["as_of"] == days[9].isoformat()
    total = detail["base_probability"] + sum(step["effect"] for step in detail["steps"])
    assert total == pytest.approx(detail["probability"])
    assert len(detail["steps"]) == 15

    # The result of a prediction appears once its five days are over.
    past = {item["as_of"]: item for item in detail["past"]}
    rows = trained.execute(
        select(PriceBar.bar_date, PriceBar.adjusted_close)
        .join(Asset, Asset.id == PriceBar.asset_id)
        .where(Asset.symbol == "AAPL")
    )
    prices = {row.bar_date: row.adjusted_close for row in rows}
    expected = float(prices[days[9]] / prices[days[4]] - 1)
    assert past[days[4].isoformat()]["actual_return"] == pytest.approx(expected)
    assert past[days[5].isoformat()]["actual_return"] is None
    finished = [item for item in detail["past"] if item["actual_return"] is not None]
    right = [(item["probability"] > 0.5) == (item["actual_return"] > 0) for item in finished]
    assert detail["record"]["count"] == len(finished) >= 5
    assert detail["record"]["right_share"] == pytest.approx(sum(right) / len(right))

    assert client.get(f"{API}/predictions/BOND2030", headers=user).json() is None
    assert client.get(f"{API}/predictions/NOPE", headers=user).status_code == 404


def test_a_model_that_saw_later_days_is_not_used(
    trained: Session, client: TestClient, sign_up: SignUp, go_to: GoTo
) -> None:
    user = sign_up("sami")
    start = replayed_days(trained)[0]
    jobs.enqueue(trained, service.JOB_TYPE)
    jobs.run_next(trained, {service.JOB_TYPE: service.update})
    assert not service.update_is_due(trained, PAUSE)

    go_to(start - timedelta(days=30))
    assert client.get(f"{API}/predictions", headers=user).json()["predictions"] == []
    assert client.get(f"{API}/predictions/AAPL", headers=user).json() is None
    assert service.update_is_due(trained, PAUSE)
    assert service.update(trained, {})["trained"] == ["trend", "anomaly"]
    assert client.get(f"{API}/predictions", headers=user).json()["model"]["version"] == 2


def test_when_an_update_is_due(session: Session, history: None) -> None:
    def finish(job_type: str, status: str, minutes_ago: int) -> None:
        moment = datetime.now(UTC) - timedelta(minutes=minutes_ago)
        session.add(Job(job_type=job_type, status=status, created_at=moment, finished_at=moment))
        session.commit()

    assert service.update_is_due(session, PAUSE)
    finish(service.JOB_TYPE, "failed", 10)
    assert not service.update_is_due(session, PAUSE)
    session.execute(update(Job).values(created_at=Job.created_at - PAUSE))
    assert service.update_is_due(session, PAUSE)

    service.update(session, {})
    finish(service.JOB_TYPE, "done", 5)
    assert not service.update_is_due(session, PAUSE)
    finish(importer.JOB_TYPE, "done", 1)
    assert service.update_is_due(session, PAUSE)
    jobs.enqueue(session, service.JOB_TYPE)
    assert not service.update_is_due(session, PAUSE)


def test_train_again_and_roll_back(trained: Session, client: TestClient, sign_up: SignUp) -> None:
    admin = sign_up("boss", role="administrator")
    assert client.post(f"{API}/admin/models/train", headers=admin).status_code == 202
    assert client.post(f"{API}/admin/models/train", headers=admin).status_code == 409
    assert jobs.run_next(trained, {service.JOB_TYPE: service.update})

    second, first = client.get(f"{API}/models", headers=admin).json()["models"][0]["versions"]
    assert (second["status"], first["status"]) == ("active", "archived")
    # The data did not change, so the result is the same and the dataset is shared.
    assert second["metrics"] == first["metrics"]
    assert trained.scalar(select(func.count()).select_from(Dataset)) == 3

    url = f"{API}/admin/models/versions/{first['id']}/activate"
    trained.execute(delete(Job))
    assert client.post(url, headers=admin).status_code == 204
    active = registry.active_version(trained, registry.TREND)
    assert active is not None and active.id == first["id"]
    entry = trained.scalars(
        select(AuditLog).where(AuditLog.action == "model.version_activated")
    ).one()
    assert entry.after_data == {"model": "trend", "version": 1}
    # The restored version catches up with the days it missed.
    trained.execute(delete(Job))
    assert client.post(f"{API}/admin/models/versions/0/activate", headers=admin).status_code == 404


def test_a_hidden_asset_is_not_learned_from(trained: Session) -> None:
    before = registry.active_version(trained, registry.TREND)
    assert before is not None and before.dataset is not None
    trained.execute(update(Asset).where(Asset.symbol == "KO").values(is_active=False))
    service.update(trained, {"retrain": True})
    after = registry.active_version(trained, registry.TREND)
    assert after is not None and after.dataset is not None
    assert after.version == before.version + 1
    assert 0 < after.dataset.row_count < before.dataset.row_count
    # Shown again, it has predictions at once.
    hidden = select(Asset.id).where(Asset.symbol == "KO").scalar_subquery()
    assert trained.scalar(
        select(func.count()).where(
            Prediction.model_version_id == after.id, Prediction.asset_id == hidden
        )
    )


def test_only_models_written_by_the_application_are_loaded(trained: Session) -> None:
    version = registry.active_version(trained, registry.TREND)
    assert version is not None and version.artifact is not None
    assert registry.load(version) is not None
    version.artifact = version.artifact[:-1] + bytes([version.artifact[-1] ^ 1])
    trained.commit()
    assert registry.load(version) is None
    assert service.update(trained, {})["trained"] == ["trend"]


def test_a_violent_day_is_an_anomaly(
    session: Session, history: None, client: TestClient, sign_up: SignUp, go_to: GoTo
) -> None:
    user = sign_up("sami")
    day = replayed_days(session)[20]
    gold = session.scalars(select(Asset.id).where(Asset.symbol == "GOLD")).one()
    change = {"close": PriceBar.close * 0.8, "adjusted_close": PriceBar.adjusted_close * 0.8}
    session.execute(
        update(PriceBar)
        .where(PriceBar.asset_id == gold, PriceBar.bar_date >= day)
        .values(low=PriceBar.low * 0.8, **change)
    )
    session.execute(
        update(PriceBar)
        .where(PriceBar.asset_id == gold, PriceBar.bar_date > day)
        .values(open=PriceBar.open * 0.8, high=PriceBar.high * 0.8)
    )
    service.update(session, {})
    # Known to the database, but still in the future of the simulation.
    assert session.scalar(
        select(Anomaly.id).where(Anomaly.asset_id == gold, Anomaly.detected_for == day)
    )

    def read() -> list[dict[str, object]]:
        answer = client.get(f"{API}/anomalies?symbol=gold&days=7", headers=user)
        return [item for item in answer.json() if item["date"] == day.isoformat()]

    go_to(day)
    assert read() == []
    go_to(day + timedelta(days=3))
    (found,) = read()
    assert found["daily_return"] == pytest.approx(-0.2, abs=0.05)
    assert found["move"] > 5
    assert found["range"] > 5


def test_nothing_before_the_first_import(
    session: Session, client: TestClient, sign_up: SignUp
) -> None:
    user = sign_up("sami")
    assert replay.get_clock(session) is None
    assert not service.update_is_due(session, PAUSE)
    empty = {"model": None, "record": None, "predictions": []}
    assert client.get(f"{API}/predictions", headers=user).json() == empty
    assert client.get(f"{API}/anomalies", headers=user).json() == []
    assert client.get(f"{API}/news/tones", headers=user).json() == []
    models = client.get(f"{API}/models", headers=user).json()["models"]
    assert [model["versions"] for model in models] == [[], [], [], []]
    assert session.scalar(select(func.count()).select_from(Prediction)) == 0
    assert session.scalar(select(func.count()).select_from(ModelVersion)) == 0
