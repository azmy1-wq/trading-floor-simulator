from fastapi import APIRouter, Depends

from app.core.database import SessionDep
from app.core.permissions import Permission, require
from app.modules.sentiment import service
from app.modules.sentiment.schemas import AssetTone

router = APIRouter(
    prefix="/news", tags=["news"], dependencies=[Depends(require(Permission.MARKET_READ))]
)


@router.get("/tones")
def read_asset_tones(session: SessionDep) -> list[AssetTone]:
    return service.read_asset_tones(session)
