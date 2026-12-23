"""Business errors and their translation into HTTP responses."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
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


class UnauthorizedError(AppError):
    status_code = 401
    code = "unauthorized"


class ForbiddenError(AppError):
    status_code = 403
    code = "forbidden"


class UnavailableError(AppError):
    status_code = 503
    code = "unavailable"


class ConflictError(AppError):
    status_code = 409
    code = "conflict"


class InvalidValueError(AppError):
    status_code = 422
    code = "invalid_value"


class TooManyRequestsError(AppError):
    status_code = 429
    code = "too_many_requests"

    def __init__(self, retry_after: int) -> None:
        minutes = max(1, round(retry_after / 60))
        super().__init__(
            f"Too many attempts. Try again in {minutes} minute{'s' if minutes > 1 else ''}."
        )
        self.retry_after = retry_after


def _response(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(
        status_code=status_code, content={"error": {"code": code, "message": message}}
    )


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    def handle_app_error(_: Request, error: AppError) -> JSONResponse:
        response = _response(error.status_code, error.code, error.message)
        if isinstance(error, TooManyRequestsError):
            response.headers["Retry-After"] = str(error.retry_after)
        return response

    @app.exception_handler(RequestValidationError)
    def handle_validation_error(_: Request, error: RequestValidationError) -> JSONResponse:
        # The default answer repeats the submitted values, passwords included.
        problems = []
        for item in error.errors():
            message = item["msg"].removeprefix("Value error, ")
            place = str(item["loc"][-1]).replace("_", " ") if item["loc"] else "body"
            # A rule about the whole form belongs to no field.
            problems.append(message if place == "body" else f"{place}: {message}")
        return _response(422, "invalid_value", "; ".join(problems))

    @app.exception_handler(OperationalError)
    def handle_database_error(_: Request, error: OperationalError) -> JSONResponse:
        logger.error("Database unavailable: %s", error.orig)
        return _response(503, "database_unavailable", "The database is unavailable.")
