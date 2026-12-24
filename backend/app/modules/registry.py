"""The list of active modules.

To add a module: create its folder, then add its router here. Import its
models in `app/modules/models.py` so that Alembic can see its tables.
"""

from fastapi import APIRouter

from app.modules.academy.router import admin_router as academy_admin_router
from app.modules.academy.router import router as academy_router
from app.modules.activity.router import router as activity_router
from app.modules.actuarial.router import router as actuarial_router
from app.modules.admin.router import router as admin_router
from app.modules.agent.router import router as agent_router
from app.modules.analysis.router import router as analysis_router
from app.modules.assistant.router import router as assistant_router
from app.modules.audit.router import router as audit_router
from app.modules.auth.router import router as auth_router
from app.modules.backtests.router import router as backtests_router
from app.modules.cards.router import router as cards_router
from app.modules.challenges.router import admin_router as challenges_admin_router
from app.modules.challenges.router import router as challenges_router
from app.modules.guide.router import router as guide_router
from app.modules.learning.router import admin_router as learning_admin_router
from app.modules.learning.router import router as learning_router
from app.modules.market.live import router as live_router
from app.modules.market.router import admin_router as market_admin_router
from app.modules.market.router import public_router as market_public_router
from app.modules.market.router import router as market_router
from app.modules.ml.router import admin_router as models_admin_router
from app.modules.ml.router import router as models_router
from app.modules.news.router import router as news_router
from app.modules.orders.router import router as orders_router
from app.modules.parameters.router import router as parameters_router
from app.modules.portfolio.router import onboarding_router
from app.modules.portfolio.router import router as portfolio_router
from app.modules.predictions.router import router as predictions_router
from app.modules.recommendations.router import router as recommendations_router
from app.modules.rewards.router import admin_router as rewards_admin_router
from app.modules.rewards.router import router as rewards_router
from app.modules.risk.router import router as risk_router
from app.modules.scenarios.router import admin_router as scenarios_admin_router
from app.modules.scenarios.router import router as scenarios_router
from app.modules.sentiment.router import router as sentiment_router
from app.modules.stress.router import router as stress_router
from app.modules.system.router import router as system_router
from app.modules.users.router import router as users_router
from app.modules.watchlist.router import router as watchlist_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(system_router)
api_router.include_router(auth_router)
api_router.include_router(users_router)
api_router.include_router(audit_router)
api_router.include_router(admin_router)
api_router.include_router(parameters_router)
api_router.include_router(live_router)
api_router.include_router(market_router)
api_router.include_router(market_public_router)
api_router.include_router(market_admin_router)
api_router.include_router(watchlist_router)
api_router.include_router(news_router)
api_router.include_router(onboarding_router)
api_router.include_router(guide_router)
api_router.include_router(portfolio_router)
api_router.include_router(activity_router)
api_router.include_router(orders_router)
api_router.include_router(risk_router)
api_router.include_router(analysis_router)
api_router.include_router(backtests_router)
api_router.include_router(predictions_router)
api_router.include_router(sentiment_router)
api_router.include_router(models_router)
api_router.include_router(models_admin_router)
api_router.include_router(stress_router)
api_router.include_router(actuarial_router)
api_router.include_router(agent_router)
api_router.include_router(recommendations_router)
api_router.include_router(learning_router)
api_router.include_router(learning_admin_router)
api_router.include_router(scenarios_router)
api_router.include_router(scenarios_admin_router)
api_router.include_router(challenges_router)
api_router.include_router(challenges_admin_router)
api_router.include_router(academy_router)
api_router.include_router(academy_admin_router)
api_router.include_router(rewards_router)
api_router.include_router(rewards_admin_router)
api_router.include_router(cards_router)
api_router.include_router(assistant_router)
