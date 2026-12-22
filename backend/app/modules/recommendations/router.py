from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.database import SessionDep
from app.core.permissions import ClientIp, Permission, require
from app.modules.recommendations import service
from app.modules.recommendations.schemas import RecommendationRead, RecommendationRequest
from app.modules.users.models import User

Trader = Annotated[User, Depends(require(Permission.TRADING_USE))]

router = APIRouter(prefix="/portfolios/{portfolio_id}/recommendations", tags=["recommendations"])


@router.get("")
def list_recommendations(
    portfolio_id: int, user: Trader, session: SessionDep
) -> list[RecommendationRead]:
    return service.list_recommendations(session, user, portfolio_id)


@router.post("", status_code=201)
def propose(
    portfolio_id: int, data: RecommendationRequest, user: Trader, session: SessionDep
) -> RecommendationRead:
    """Calculate a better split. Nothing is traded."""
    return service.propose(session, user, portfolio_id, data.profile)


@router.post("/{recommendation_id}/accept")
def accept(
    portfolio_id: int, recommendation_id: int, user: Trader, session: SessionDep, ip: ClientIp
) -> RecommendationRead:
    """Send the orders of the recommendation."""
    return service.accept(session, user, portfolio_id, recommendation_id, ip)


@router.post("/{recommendation_id}/dismiss")
def dismiss(
    portfolio_id: int, recommendation_id: int, user: Trader, session: SessionDep
) -> RecommendationRead:
    return service.dismiss(session, user, portfolio_id, recommendation_id)
