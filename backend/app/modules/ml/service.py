"""Keeps the models up to date: train them, apply them to new days, choose a version."""

import logging
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, NotFoundError
from app.modules.audit import service as audit
from app.modules.explanations.models import Explanation
from app.modules.jobs import service as jobs
from app.modules.market import importer, replay
from app.modules.market.models import Asset
from app.modules.ml import registry
from app.modules.ml.models import Model, ModelVersion
from app.modules.ml.schemas import (
    ModelRead,
    ModelsRead,
    TrainingRead,
    VariableImportance,
    VersionRead,
)
from app.modules.predictions import service as predictions
from app.modules.sentiment import service as sentiment
from app.modules.users.models import User

JOB_TYPE = "ml.update"

logger = logging.getLogger(__name__)


def _fits_the_clock(session: Session, version: ModelVersion | None) -> bool:
    """False when the model saw days that the simulation has not reached yet."""
    clock = replay.get_clock(session)
    return (
        version is not None
        and version.trained_until is not None
        and clock is not None
        and version.trained_until <= clock.market_date
    )


def update_is_due(session: Session, pause: timedelta) -> bool:
    """True after an import, or when a model is missing. A failure waits before a new try."""
    if replay.get_clock(session) is None or jobs.is_pending(session, JOB_TYPE):
        return False
    attempt = jobs.last_attempt(session, JOB_TYPE)
    success = jobs.last_success(session, JOB_TYPE)
    if attempt is None:
        return True
    if success is None or success < attempt:
        return datetime.now(UTC) - attempt > pause
    trend = registry.active_version(session, registry.TREND)
    imported = jobs.last_success(session, importer.JOB_TYPE)
    return (
        (imported is not None and imported > attempt)
        or not all(
            _fits_the_clock(session, registry.active_version(session, code))
            for code in (registry.TREND, registry.ANOMALY)
        )
        or registry.active_version(session, registry.BAD_LOANS) is None
        # Models trained before the agent existed.
        or (trend is not None and not predictions.has_trial(session, trend))
    )


def update(session: Session, parameters: dict[str, Any]) -> dict[str, Any]:
    """Job of the worker. With `retrain`, new versions are trained in every case."""
    # Loaded here: the API does not need these large libraries.
    import numpy as np

    from app.modules.ml import features, training
    from app.modules.stress import macro_models

    clock, first = replay.get_clock(session), replay.first_day(session)
    if clock is None or first is None:
        raise ValueError("Import market data first.")
    # The models stop learning before the first day of the replay. Everything the
    # simulation shows is therefore new to them, even after a restart.
    until = min(first, clock.market_date)
    market = features.load_market(session)
    trend, anomalies = features.trend_samples(market), features.anomaly_samples(market)
    # An asset hidden by an administrator is no longer learned from. Predictions still exist
    # for it, so that showing it again needs no training.
    used = list(session.scalars(select(Asset.id).where(Asset.is_active)))
    learned_trend = trend.select(np.isin(trend.assets, used))
    learned_days = anomalies.select(np.isin(anomalies.assets, used))
    trained = []

    def prepare(code: str) -> tuple[ModelVersion, Any]:
        version = registry.active_version(session, code)
        if version is not None and not parameters.get("retrain"):
            fitted = registry.load(version)
            same_kind = version.dataset and version.dataset.is_synthetic == market.is_synthetic
            if fitted is not None and same_kind and _fits_the_clock(session, version):
                return version, fitted
        result = (
            training.train_trend(learned_trend, until)
            if code == registry.TREND
            else training.train_anomalies(learned_days, until)
        )
        trained.append(code)
        return registry.save(session, code, result, until, market.is_synthetic), result.fitted

    version, fitted = prepare(registry.TREND)
    added = predictions.store_predictions(session, version, fitted, trend)
    predictions.store_trial(session, version, learned_trend)
    session.commit()
    version, fitted = prepare(registry.ANOMALY)
    found = predictions.store_anomalies(session, version, fitted, anomalies)
    session.commit()
    read = sentiment.read_new_articles(session)
    session.commit()
    if macro_models.update(session, retrain=bool(parameters.get("retrain"))):
        trained.append(registry.BAD_LOANS)
    session.commit()
    return {"trained": trained, "predictions": added, "anomalies": found, "articles": read}


def read_models(session: Session) -> ModelsRead:
    versions = defaultdict(list)
    for version in registry.list_versions(session):
        versions[version.model_id].append(version)
    importance = {
        item.model_version_id: item.contributions
        for item in session.scalars(
            select(Explanation).where(Explanation.model_version_id.is_not(None))
        )
    }
    models = []
    for model in session.scalars(select(Model).order_by(Model.id)):
        active = next((v for v in versions[model.id] if v.status == "active"), None)
        variables = [
            VariableImportance(**item) for item in importance.get(active.id if active else 0, [])
        ]
        models.append(
            ModelRead(
                code=model.code,
                name=model.name,
                description=model.description,
                versions=[VersionRead.model_validate(version) for version in versions[model.id]],
                importance=sorted(variables, key=lambda item: item.size, reverse=True),
            )
        )
    recent = jobs.list_recent(session, JOB_TYPE, limit=1)
    return ModelsRead(
        models=models, last_training=TrainingRead.model_validate(recent[0]) if recent else None
    )


def request_training(session: Session, actor: User, ip: str | None) -> None:
    if jobs.is_pending(session, JOB_TYPE):
        raise ConflictError("The models are already being updated.")
    if replay.get_clock(session) is None:
        raise ConflictError("Import market data first.")
    job = jobs.enqueue(session, JOB_TYPE, user_id=actor.id, parameters={"retrain": True})
    audit.record(
        session, "models.training_requested", "job", user_id=actor.id, entity_id=job.id, ip=ip
    )
    session.commit()


def activate(session: Session, actor: User, version_id: int, ip: str | None) -> None:
    """Go back to an earlier version, or forward again."""
    version = session.get(ModelVersion, version_id)
    if version is None:
        raise NotFoundError("Unknown version.")
    if version.status == "active":
        return
    if version.trained_until and not _fits_the_clock(session, version):
        raise ConflictError(
            "This version learned from days that the simulation has not reached yet."
        )
    if jobs.is_pending(session, JOB_TYPE):
        raise ConflictError("The models are being updated. Try again in a minute.")
    before = registry.active_version(session, version.model.code)
    registry.make_active(session, version)
    audit.record(
        session,
        "model.version_activated",
        "model_version",
        user_id=actor.id,
        entity_id=version.id,
        before={"model": version.model.code, "version": before.version if before else None},
        after={"model": version.model.code, "version": version.version},
        ip=ip,
    )
    # The version may have missed the days imported since it was archived.
    jobs.enqueue(session, JOB_TYPE)
    session.commit()
