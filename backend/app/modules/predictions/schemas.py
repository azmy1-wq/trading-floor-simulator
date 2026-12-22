import datetime as dt

from pydantic import BaseModel


class ModelSummary(BaseModel):
    version: int
    trained_until: dt.date
    horizon_days: int
    is_synthetic: bool
    # False when a constant answer was as good during validation.
    is_useful: bool


class TrackRecord(BaseModel):
    """Finished predictions of the replay, on days the model had never seen."""

    count: int
    right_share: float
    up_share: float


class PredictionRead(BaseModel):
    symbol: str
    name: str
    as_of: dt.date
    probability: float
    main_variable: str


class PredictionsRead(BaseModel):
    model: ModelSummary | None
    record: TrackRecord | None
    predictions: list[PredictionRead]


class Step(BaseModel):
    """`effect`: change of the probability. The effects lead from the base to the prediction."""

    name: str
    value: float
    effect: float


class PastPrediction(BaseModel):
    as_of: dt.date
    probability: float
    # Empty while the predicted days are not over.
    actual_return: float | None


class AssetPrediction(BaseModel):
    as_of: dt.date
    probability: float
    base_probability: float
    steps: list[Step]
    past: list[PastPrediction]
    record: TrackRecord | None
    model: ModelSummary


class AnomalyRead(BaseModel):
    symbol: str
    name: str
    date: dt.date
    daily_return: float
    move: float
    volume: float
    range: float
