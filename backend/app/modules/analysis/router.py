from typing import Annotated

from fastapi import APIRouter, Depends, Query

from app.core.database import SessionDep
from app.core.permissions import Permission, require
from app.modules.analysis import service
from app.modules.analysis.schemas import AnalysisRead

router = APIRouter(
    prefix="/market/assets/{symbol}",
    tags=["analysis"],
    dependencies=[Depends(require(Permission.MARKET_READ))],
)


@router.get("/analysis")
def read_analysis(
    symbol: str, session: SessionDep, days: Annotated[int, Query(ge=7, le=2500)] = 365
) -> AnalysisRead:
    return service.read_analysis(session, symbol, days)
