"""Versions of the models: save, load, choose the active one."""

import logging
import pickle
from collections.abc import Sequence
from datetime import date
from typing import TYPE_CHECKING, Any

import numpy as np
from cryptography.exceptions import InvalidTag
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.encryption import decrypt_bytes, encrypt_bytes
from app.modules.explanations.models import SHAP, Explanation
from app.modules.ml.models import Dataset, Model, ModelVersion

if TYPE_CHECKING:
    from app.modules.ml.training import Trained

logger = logging.getLogger(__name__)

TREND, ANOMALY, TONE = "trend", "anomaly", "news_tone"
BAD_LOANS = "bad_loans"
CONTEXT = "model_versions.artifact"


def active_version(session: Session, code: str) -> ModelVersion | None:
    return session.scalar(
        select(ModelVersion).join(Model).where(Model.code == code, ModelVersion.status == "active")
    )


def load(version: ModelVersion) -> Any | None:
    """The trained model, or None when it cannot be read any more."""
    if version.artifact is None:
        return None
    try:
        data = decrypt_bytes(version.artifact, CONTEXT)
        # The encryption proves that this application wrote the content.
        return pickle.loads(data)  # noqa: S301
    except (InvalidTag, pickle.UnpicklingError, AttributeError, ImportError, ValueError) as error:
        logger.warning("Model version %s cannot be read: %r", version.id, error)
        return None


def make_active(session: Session, version: ModelVersion) -> None:
    """Archive the current version first: only one may be active."""
    session.execute(
        update(ModelVersion)
        .where(ModelVersion.model_id == version.model_id, ModelVersion.status == "active")
        .values(status="archived")
    )
    version.status = "active"
    session.flush()


def add_version(session: Session, code: str, **values: Any) -> ModelVersion:
    model = session.scalars(select(Model).where(Model.code == code)).one()
    last = session.scalar(
        select(func.max(ModelVersion.version)).where(ModelVersion.model_id == model.id)
    )
    version = ModelVersion(model_id=model.id, version=(last or 0) + 1, status="archived", **values)
    session.add(version)
    session.flush()
    make_active(session, version)
    return version


def save_dataset(
    session: Session,
    code: str,
    *,
    checksum: str,
    description: str,
    first_day: date,
    last_day: date,
    row_count: int,
    is_synthetic: bool,
) -> Dataset:
    """Describe the data of a training. The same data is described once."""
    known = session.scalar(
        select(Dataset).where(Dataset.name == code, Dataset.checksum == checksum)
    )
    if known is not None:
        return known
    last = session.scalar(select(func.max(Dataset.version)).where(Dataset.name == code))
    dataset = Dataset(
        name=code,
        version=(last or 0) + 1,
        description=description,
        first_day=first_day,
        last_day=last_day,
        row_count=row_count,
        checksum=checksum,
        is_synthetic=is_synthetic,
    )
    session.add(dataset)
    session.flush()
    return dataset


def save(
    session: Session, code: str, trained: "Trained", until: date, is_synthetic: bool
) -> ModelVersion:
    """Keep a trained model as the new active version."""
    days = trained.samples.days
    assets = len(np.unique(trained.samples.assets))
    dataset = save_dataset(
        session,
        code,
        checksum=trained.checksum,
        description=f"Daily history of {assets} assets, without bonds",
        first_day=days.min().item(),
        last_day=days.max().item(),
        row_count=len(days),
        is_synthetic=is_synthetic,
    )
    version = add_version(
        session,
        code,
        dataset_id=dataset.id,
        algorithm=trained.algorithm,
        settings=trained.settings,
        features=trained.features,
        metrics=trained.metrics,
        trained_until=until,
        artifact=encrypt_bytes(pickle.dumps(trained.fitted), CONTEXT),
    )
    if trained.importance is not None:
        session.add(
            Explanation(model_version_id=version.id, method=SHAP, contributions=trained.importance)
        )
    return version


def list_versions(session: Session) -> Sequence[ModelVersion]:
    return session.scalars(
        select(ModelVersion).order_by(ModelVersion.model_id, ModelVersion.version.desc())
    ).all()
