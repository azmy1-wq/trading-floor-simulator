from datetime import date
from typing import Any

from sqlalchemy import BigInteger, Date, Float, ForeignKey, Identity, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base


class Prediction(Base):
    """Probability that an asset is higher some days later, at the close of a day.

    The real result is not stored: it is read from the prices once the
    simulation has reached it.
    """

    __tablename__ = "predictions"
    __table_args__ = (UniqueConstraint("model_version_id", "asset_id", "as_of"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    model_version_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id"))
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"))
    as_of: Mapped[date] = mapped_column(Date)
    probability: Mapped[float] = mapped_column(Float)


class TrialPrediction(Base):
    """A prediction made while the model was judged, by a copy trained on earlier days only.

    They cover years before the replay, and serve to test the trading agent.
    """

    __tablename__ = "trial_predictions"

    model_version_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id"), primary_key=True)
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"), primary_key=True)
    as_of: Mapped[date] = mapped_column(Date, primary_key=True)
    probability: Mapped[float] = mapped_column(Float)
    # Share of rises in the days that this copy learned from.
    usual: Mapped[float] = mapped_column(Float)


class Anomaly(Base):
    """A day on which an asset behaved very differently from its previous weeks."""

    __tablename__ = "anomalies"
    __table_args__ = (UniqueConstraint("model_version_id", "asset_id", "detected_for"),)

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    model_version_id: Mapped[int] = mapped_column(ForeignKey("model_versions.id"))
    asset_id: Mapped[int] = mapped_column(ForeignKey("assets.id"))
    detected_for: Mapped[date] = mapped_column(Date)
    score: Mapped[float] = mapped_column(Float)
    # How many times the usual: move, volume, range.
    details: Mapped[dict[str, Any]] = mapped_column(JSONB)
