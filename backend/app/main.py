import asyncio
import contextlib
import logging
from collections.abc import AsyncIterator, Awaitable, Callable

from fastapi import FastAPI, Request, Response

from app.core.config import get_settings
from app.core.encryption import master_secret
from app.core.errors import register_error_handlers
from app.modules.market.live import hub
from app.modules.registry import api_router


@contextlib.asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    listener = asyncio.create_task(hub.listen())
    yield
    listener.cancel()
    with contextlib.suppress(asyncio.CancelledError):
        await listener


async def add_security_headers(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    """The web server adds the headers of the pages. These protect the data."""
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    # A shared computer must not keep a portfolio or a profile on its disk.
    response.headers.setdefault("Cache-Control", "no-store")
    return response


def create_app() -> FastAPI:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logging.getLogger("alembic").setLevel(logging.WARNING)
    master_secret()  # Stops here, with a clear message, when the secret is missing.
    is_production = get_settings().environment == "production"
    app = FastAPI(
        title="Trading Floor Simulator API",
        version="0.2.0",
        lifespan=lifespan,
        docs_url=None if is_production else "/api/docs",
        redoc_url=None,
        openapi_url=None if is_production else "/api/openapi.json",
    )
    register_error_handlers(app)
    app.middleware("http")(add_security_headers)
    app.include_router(api_router)
    return app


app = create_app()
