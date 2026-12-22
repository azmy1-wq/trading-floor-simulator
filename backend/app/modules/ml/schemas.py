import datetime as dt
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict


class DatasetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    version: int
    description: str
    first_day: dt.date
    last_day: dt.date
    row_count: int
    checksum: str
    is_synthetic: bool


class VersionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    version: int
    status: Literal["active", "archived"]
    algorithm: str
    settings: dict[str, Any]
    metrics: dict[str, Any]
    trained_until: dt.date | None
    created_at: dt.datetime
    dataset: DatasetRead | None


class VariableImportance(BaseModel):
    """`size`: average effect, in log-odds. `loss`: ROC-AUC lost without the variable."""

    name: str
    size: float
    loss: float


class ModelRead(BaseModel):
    code: str
    name: str
    description: str
    versions: list[VersionRead]
    # Variables of the active version, the most important first.
    importance: list[VariableImportance]


class TrainingRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    status: Literal["queued", "running", "done", "failed"]
    error: str | None
    created_at: dt.datetime
    finished_at: dt.datetime | None


class ModelsRead(BaseModel):
    models: list[ModelRead]
    last_training: TrainingRead | None
