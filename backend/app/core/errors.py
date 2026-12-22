"""Business errors and their translation into HTTP responses."""

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import OperationalError

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Base of the errors a service can raise. The message is shown to the user."""

    status_code = 400
    code = "bad_request"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


def _response(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code, content={"error": {"code": code, "message": message}}
    )


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    def handle_app_error(_: Request, error: AppError) -> JSONResponse:
        return _response(error.status_code, error.code, error.message)

    @app.exception_handler(OperationalError)
    def handle_database_error(_: Request, error: OperationalError) -> JSONResponse:
        logger.error("Database unavailable: %s", error.orig)
        return _response(503, "database_unavailable", "The database is unavailable.")
