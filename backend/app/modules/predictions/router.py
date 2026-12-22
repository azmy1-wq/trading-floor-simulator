from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.database import SessionDep
from app.core.permissions import Permission, require
from app.modules.predictions import service
from app.modules.predictions.schemas import AnomalyRead, AssetPrediction, PredictionsRead

router = APIRouter(tags=["predictions"], dependencies=[Depends(require(Permission.MARKET_READ))])


@router.get("/predictions")
def read_predictions(session: SessionDep) -> PredictionsRead:
    return service.read_predictions(session)


@router.get("/predictions/{symbol}")
def read_asset_prediction(symbol: str, session: SessionDep) -> AssetPrediction | None:
    return service.read_asset_prediction(session, symbol)


@router.get("/anomalies")
def read_anomalies(
    session: SessionDep,
    symbol: str | None = None,
    days: Annotated[int, Query(ge=1, le=2500)] = 90,
) -> list[AnomalyRead]:
    return service.read_anomalies(session, symbol, days)
