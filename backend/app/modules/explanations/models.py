from typing import Any

from sqlalchemy import BigInteger, CheckConstraint, Float, ForeignKey, Identity, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base

# SHAP values, see `shap_explainer.py`.
SHAP = "shap"
# Exact split between the shocks, see `shapley.py`.
SHAPLEY = "shapley"


class Explanation(Base):
    """Why a model gave one result, or what it looks at in general."""

    __tablename__ = "explanations"
    __table_args__ = (
        CheckConstraint(
            "num_nonnulls(prediction_id, model_version_id, stress_run_id) = 1", name="one_subject"
        ),
    )

    id: Mapped[int] = mapped_column(BigInteger, Identity(always=True), primary_key=True)
    prediction_id: Mapped[int | None] = mapped_column(ForeignKey("predictions.id"), unique=True)
    model_version_id: Mapped[int | None] = mapped_column(
        ForeignKey("model_versions.id"), unique=True
    )
    stress_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("stress_runs.id", ondelete="CASCADE"), unique=True
    )
    method: Mapped[str] = mapped_column(String(30))
    # What the model answers before it reads any variable. Empty for a whole model.
    base_value: Mapped[float | None] = mapped_column(Float)
    contributions: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
