"""One error shape for the whole API: {"error": {code, message, details, request_id}}."""

import logging
from typing import Any

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

logger = logging.getLogger(__name__)


class AppError(Exception):
    """Base class for expected errors whose message is safe to show to clients."""

    status_code = 400
    code = "bad_request"

    def __init__(self, message: str, details: Any = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details


class NotFoundError(AppError):
    status_code = 404
    code = "not_found"


class UpstreamError(AppError):
    status_code = 502
    code = "upstream_error"


class LLMNotConfiguredError(AppError):
    status_code = 503
    code = "llm_not_configured"

    def __init__(self) -> None:
        super().__init__("No LLM is configured. Set CODEMIND_LLM_MODEL and CODEMIND_LLM_API_KEY.")


class ConflictError(AppError):
    status_code = 409
    code = "conflict"


def error_body(code: str, message: str, request_id: str, details: Any = None) -> dict:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details,
            "request_id": request_id,
        }
    }


def _response(
    request: Request, status: int, code: str, message: str, details: Any = None
) -> JSONResponse:
    request_id = getattr(request.state, "request_id", "-")
    return JSONResponse(error_body(code, message, request_id, details), status_code=status)


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def app_error(request: Request, exc: AppError) -> JSONResponse:
        return _response(request, exc.status_code, exc.code, exc.message, exc.details)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Leave out the submitted values: they may contain secrets.
        details = [{"loc": e["loc"], "message": e["msg"]} for e in exc.errors()]
        return _response(
            request, 422, "validation_error", "Request validation failed", jsonable_encoder(details)
        )

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException) -> JSONResponse:
        return _response(request, exc.status_code, "http_error", str(exc.detail))

    @app.exception_handler(Exception)
    async def unhandled_error(request: Request, exc: Exception) -> JSONResponse:
        logger.error("Unhandled error on %s", request.url.path, exc_info=exc)
        return _response(request, 500, "internal_error", "An unexpected error occurred")
