"""Predictions and anomalies: calculated by the worker, read up to the simulated date."""

from collections import defaultdict
from collections.abc import Iterable
from datetime import date, timedelta
from math import exp
from typing import TYPE_CHECKING, Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import distinct_on, insert
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError
from app.modules.explanations.models import SHAP, Explanation
from app.modules.market import replay
from app.modules.market.models import Asset, PriceBar
from app.modules.ml import registry
from app.modules.ml.models import ModelVersion
from app.modules.predictions.models import Anomaly, Prediction, TrialPrediction
from app.modules.predictions.schemas import (
    AnomalyRead,
    AssetPrediction,
    ModelSummary,
    PastPrediction,
    PredictionRead,
    PredictionsRead,
    Step,
    TrackRecord,
)

if TYPE_CHECKING:
    from app.modules.ml.features import Samples, TrendSamples

BATCH = 1000
PAST_SHOWN = 20


def _in_batches(rows: list[dict[str, Any]]) -> Iterable[list[dict[str, Any]]]:
    return (rows[start : start + BATCH] for start in range(0, len(rows), BATCH))


def store_predictions(
    session: Session, version: ModelVersion, fitted: Any, samples: "TrendSamples"
) -> int:
    """Predict every stored day that the model did not learn from, once.

    Days later than the simulated date are calculated too. They use only their
    own past, and reading them is refused until the simulation reaches them.
    """
    import numpy as np

    from app.modules.explanations import shap_explainer

    done = {
        (asset, day)
        for asset, day in session.execute(
            select(Prediction.asset_id, Prediction.as_of).where(
                Prediction.model_version_id == version.id
            )
        )
    }
    learned = samples.target_days < np.datetime64(version.trained_until, "D")
    recent = samples.days >= np.datetime64(version.trained_until, "D") - np.timedelta64(14, "D")
    pairs = zip(samples.assets.tolist(), samples.days.tolist(), strict=True)
    missing = np.array([pair not in done for pair in pairs], dtype=bool)
    new = samples.select(~learned & recent & missing)
    if len(new.days) == 0:
        return 0
    chances = fitted.predict_proba(new.values)[:, 1]
    base, contributions = shap_explainer.explain(fitted, new.values)
    rows = [
        {
            "model_version_id": version.id,
            "asset_id": asset,
            "as_of": day,
            "probability": float(chance),
        }
        for asset, day, chance in zip(new.assets.tolist(), new.days.tolist(), chances, strict=True)
    ]
    ids: dict[tuple[int, date], int] = {}
    for batch in _in_batches(rows):
        for row in session.execute(
            insert(Prediction)
            .values(batch)
            .returning(Prediction.id, Prediction.asset_id, Prediction.as_of)
        ):
            ids[row.asset_id, row.as_of] = row.id
    explanations = [
        {
            "prediction_id": ids[row["asset_id"], row["as_of"]],
            "method": SHAP,
            "base_value": base,
            "contributions": [
                {"name": name, "value": float(value), "contribution": float(part)}
                for name, value, part in zip(version.features, values, parts, strict=True)
            ],
        }
        for row, values, parts in zip(rows, new.values, contributions, strict=True)
    ]
    for batch in _in_batches(explanations):
        session.execute(insert(Explanation).values(batch))
    return len(rows)


def has_trial(session: Session, version: ModelVersion) -> bool:
    query = select(TrialPrediction.asset_id).where(TrialPrediction.model_version_id == version.id)
    return session.scalar(query.limit(1)) is not None


def store_trial(session: Session, version: ModelVersion, samples: "TrendSamples") -> None:
    """Keep what the model would have predicted before the replay, without seeing the future."""
    from app.modules.ml import training

    if has_trial(session, version) or version.trained_until is None:
        return
    rows = [
        {
            "model_version_id": version.id,
            "asset_id": asset,
            "as_of": day,
            "probability": chance,
            "usual": usual,
        }
        for asset, day, chance, usual in training.trial(samples, version.trained_until)
    ]
    for batch in _in_batches(rows):
        session.execute(insert(TrialPrediction).values(batch))


def store_anomalies(
    session: Session, version: ModelVersion, fitted: Any, samples: "Samples"
) -> int:
    """Keep the days that the model finds unusual. Returns how many are new."""
    unusual = samples.select(fitted.predict(samples.values) == -1)
    if len(unusual.days) == 0:
        return 0
    rows = [
        {
            "model_version_id": version.id,
            "asset_id": asset,
            "detected_for": day,
            "score": float(-score),
            "details": dict(zip(version.features, values.tolist(), strict=True)),
        }
        for asset, day, score, values in zip(
            unusual.assets.tolist(),
            unusual.days.tolist(),
            fitted.score_samples(unusual.values),
            unusual.values,
            strict=True,
        )
    ]
    added = 0
    for batch in _in_batches(rows):
        statement = insert(Anomaly).values(batch).on_conflict_do_nothing().returning(Anomaly.id)
        added += len(session.execute(statement).all())
    return added


def summarise(version: ModelVersion) -> ModelSummary:
    scores = version.metrics["scores"]
    model, constant = scores[version.algorithm], scores["always_same"]
    if version.trained_until is None or version.dataset is None:
        raise ValueError("A trend model always has a training date.")
    return ModelSummary(
        version=version.version,
        trained_until=version.trained_until,
        horizon_days=version.settings["horizon_days"],
        is_synthetic=version.dataset.is_synthetic,
        is_useful=model["brier"] < constant["brier"] and model["roc_auc"] > 0.5,
    )


def current_model(session: Session) -> tuple[ModelVersion, date] | None:
    """The active trend model and the simulated date, unless the model saw later days."""
    clock = replay.get_clock(session)
    version = registry.active_version(session, registry.TREND)
    if clock is None or version is None or version.trained_until is None:
        return None
    if version.trained_until > clock.market_date:
        return None
    return version, clock.market_date


def _results(
    session: Session, version: ModelVersion, today: date, asset_id: int | None = None
) -> dict[int, dict[date, float]]:
    """Return after each day, over the horizon, when the last day is over at the market date."""
    horizon = version.settings["horizon_days"]
    query = (
        select(PriceBar.asset_id, PriceBar.bar_date, PriceBar.adjusted_close)
        .where(PriceBar.bar_date < today)
        .where(PriceBar.bar_date >= (version.trained_until or today) - timedelta(days=14))
        .order_by(PriceBar.asset_id, PriceBar.bar_date)
    )
    if asset_id is not None:
        query = query.where(PriceBar.asset_id == asset_id)
    prices: dict[int, list[tuple[date, float]]] = defaultdict(list)
    for asset, day, close in session.execute(query):
        prices[asset].append((day, float(close)))
    return {
        asset: {
            day: later / close - 1
            for (day, close), (_, later) in zip(bars, bars[horizon:], strict=False)
        }
        for asset, bars in prices.items()
    }


def _record(pairs: list[tuple[float, float]]) -> TrackRecord | None:
    """Pairs of probability and real return."""
    if not pairs:
        return None
    return TrackRecord(
        count=len(pairs),
        right_share=sum((chance > 0.5) == (result > 0) for chance, result in pairs) / len(pairs),
        up_share=sum(result > 0 for _, result in pairs) / len(pairs),
    )


def _size(part: dict[str, Any]) -> float:
    return abs(float(part["contribution"]))


def read_predictions(session: Session) -> PredictionsRead:
    """The last prediction of each asset, the most confident first."""
    current = current_model(session)
    if current is None:
        return PredictionsRead(model=None, record=None, predictions=[])
    version, today = current
    mine = (Prediction.model_version_id == version.id, Prediction.as_of < today)
    rows = session.execute(
        select(Prediction, Asset, Explanation)
        .join(Asset, Asset.id == Prediction.asset_id)
        .join(Explanation, Explanation.prediction_id == Prediction.id)
        .where(*mine, Asset.is_active)
        .order_by(Prediction.asset_id, Prediction.as_of.desc())
        .ext(distinct_on(Prediction.asset_id))
    ).unique()
    latest = [
        PredictionRead(
            symbol=asset.symbol,
            name=asset.name,
            as_of=item.as_of,
            probability=item.probability,
            main_variable=max(why.contributions, key=_size)["name"],
        )
        for item, asset, why in rows
    ]
    results = _results(session, version, today)
    finished = [
        (chance, results[asset][day])
        for asset, day, chance in session.execute(
            select(Prediction.asset_id, Prediction.as_of, Prediction.probability).where(*mine)
        )
        if day in results.get(asset, {})
    ]
    return PredictionsRead(
        model=summarise(version),
        record=_record(finished),
        predictions=sorted(latest, key=lambda item: abs(item.probability - 0.5), reverse=True),
    )


def latest_chances(
    session: Session, fresh: timedelta
) -> tuple[int | None, dict[int, tuple[float, float]]]:
    """The active version, then the last recent chance of a rise of each asset and the usual one."""
    current = current_model(session)
    if current is None:
        return None, {}
    version, today = current
    rows = session.execute(
        select(Prediction.asset_id, Prediction.probability)
        .where(
            Prediction.model_version_id == version.id,
            Prediction.as_of < today,
            Prediction.as_of >= today - fresh,
        )
        .order_by(Prediction.asset_id, Prediction.as_of.desc())
        .ext(distinct_on(Prediction.asset_id))
    )
    usual = float(version.metrics["up_share"])
    return version.id, {asset: (chance, usual) for asset, chance in rows}


def sigmoid(value: float) -> float:
    return 1 / (1 + exp(-value))


def steps(base: float, contributions: list[dict[str, Any]]) -> list[Step]:
    """Turn log-odds into points of probability, the largest contribution first."""
    result, position = [], base
    for part in sorted(contributions, key=_size, reverse=True):
        following = position + part["contribution"]
        effect = sigmoid(following) - sigmoid(position)
        result.append(Step(name=part["name"], value=part["value"], effect=effect))
        position = following
    return result


def read_asset_prediction(session: Session, symbol: str) -> AssetPrediction | None:
    """The last prediction of an asset with its explanation, then the previous ones."""
    asset = session.scalar(select(Asset).where(Asset.symbol == symbol.upper(), Asset.is_active))
    if asset is None:
        raise NotFoundError(f"Unknown asset: {symbol}")
    current = current_model(session)
    if current is None:
        return None
    version, today = current
    items = session.scalars(
        select(Prediction)
        .where(
            Prediction.model_version_id == version.id,
            Prediction.asset_id == asset.id,
            Prediction.as_of < today,
        )
        .order_by(Prediction.as_of.desc())
    ).all()
    if not items:
        return None
    explanation = session.scalars(
        select(Explanation).where(Explanation.prediction_id == items[0].id)
    ).one()
    base = explanation.base_value or 0.0
    results = _results(session, version, today, asset.id).get(asset.id, {})
    past = [
        PastPrediction(
            as_of=item.as_of, probability=item.probability, actual_return=results.get(item.as_of)
        )
        for item in items
    ]
    return AssetPrediction(
        as_of=items[0].as_of,
        probability=items[0].probability,
        base_probability=sigmoid(base),
        steps=steps(base, explanation.contributions),
        past=past[:PAST_SHOWN],
        record=_record(
            [(item.probability, results[item.as_of]) for item in items if item.as_of in results]
        ),
        model=summarise(version),
    )


def read_anomalies(session: Session, symbol: str | None, days: int) -> list[AnomalyRead]:
    """Unusual days already over at the market date, latest first."""
    clock = replay.get_clock(session)
    version = registry.active_version(session, registry.ANOMALY)
    if clock is None or version is None:
        return []
    previous = (
        select(func.max(PriceBar.bar_date))
        .where(PriceBar.asset_id == Anomaly.asset_id, PriceBar.bar_date < Anomaly.detected_for)
        .correlate(Anomaly)
        .scalar_subquery()
    )
    close = PriceBar.__table__.alias("close")
    before = PriceBar.__table__.alias("before")
    query = (
        select(Anomaly, Asset, close.c.adjusted_close / before.c.adjusted_close - 1)
        .join(Asset, Asset.id == Anomaly.asset_id)
        .join(
            close,
            (close.c.asset_id == Anomaly.asset_id) & (close.c.bar_date == Anomaly.detected_for),
        )
        .join(before, (before.c.asset_id == Anomaly.asset_id) & (before.c.bar_date == previous))
        .where(
            Anomaly.model_version_id == version.id,
            Anomaly.detected_for < clock.market_date,
            Anomaly.detected_for >= clock.market_date - timedelta(days=days),
            Asset.is_active,
        )
        .order_by(Anomaly.detected_for.desc(), Anomaly.score.desc())
    )
    if symbol:
        query = query.where(Asset.symbol == symbol.upper())
    return [
        AnomalyRead(
            symbol=asset.symbol,
            name=asset.name,
            date=item.detected_for,
            daily_return=float(change),
            **item.details,
        )
        for item, asset, change in session.execute(query).unique()
    ]
