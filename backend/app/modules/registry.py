"""The list of active modules.

To add a module: create its folder, then add its router here. Import its
models in `app/modules/models.py` so that Alembic can see its tables.
"""

from fastapi import APIRouter

from app.modules.parameters.router import router as parameters_router
from app.modules.system.router import router as system_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(system_router)
api_router.include_router(parameters_router)
