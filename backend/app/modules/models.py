"""Imports every table so that Alembic compares the full schema."""

from app.modules.actuarial import models as actuarial
from app.modules.agent import models as agent
from app.modules.audit import models as audit
from app.modules.auth import models as auth
from app.modules.backtests import models as backtests
from app.modules.explanations import models as explanations
from app.modules.jobs import models as jobs
from app.modules.market import models as market
from app.modules.ml import models as ml
from app.modules.news import models as news
from app.modules.orders import models as orders
from app.modules.parameters import models as parameters
from app.modules.portfolio import models as portfolio
from app.modules.predictions import models as predictions
from app.modules.recommendations import models as recommendations
from app.modules.sentiment import models as sentiment
from app.modules.stress import models as stress
from app.modules.users import models as users

__all__ = [
    "actuarial",
    "agent",
    "recommendations",
    "audit",
    "auth",
    "backtests",
    "explanations",
    "jobs",
    "market",
    "ml",
    "news",
    "orders",
    "parameters",
    "portfolio",
    "predictions",
    "sentiment",
    "stress",
    "users",
]
