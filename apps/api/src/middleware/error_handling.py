"""Centralized exception handlers producing safe, structured JSON error responses."""

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from backend.platform.errors.exceptions import AppError
from backend.platform.observability.logging import correlation_id_ctx, get_logger

logger = get_logger("matrix.api.errors")


def _correlation_id_for(request: Request) -> str:
    return getattr(request.state, "correlation_id", correlation_id_ctx.get())


def register_error_handlers(app: FastAPI) -> None:
    """Attach global FastAPI exception handlers without leaking stack traces or secrets."""

    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError) -> JSONResponse:
        correlation_id = _correlation_id_for(request)
        logger.warning(
            "Handled application error",
            extra={
                "correlation_id": correlation_id,
                "extra_fields": {"code": exc.code, "status_code": exc.status_code},
            },
        )
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "error": {
                    "code": exc.code,
                    "message": exc.message,
                    "correlation_id": correlation_id,
                    "details": exc.details,
                }
            },
        )

    @app.exception_handler(RequestValidationError)
    async def handle_validation_error(
        request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        correlation_id = _correlation_id_for(request)
        sanitized_errors = [
            {
                "field": ".".join(str(part) for part in err.get("loc", ())),
                "message": err.get("msg", "Invalid input"),
                "type": err.get("type", "value_error"),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={
                "error": {
                    "code": "VALIDATION_FAILED",
                    "message": "Request validation failed.",
                    "correlation_id": correlation_id,
                    "details": {"fields": sanitized_errors},
                }
            },
        )

    @app.exception_handler(Exception)
    async def handle_unexpected_error(request: Request, exc: Exception) -> JSONResponse:
        correlation_id = _correlation_id_for(request)
        logger.error(
            "Unhandled server exception",
            extra={
                "correlation_id": correlation_id,
                "extra_fields": {"error_type": exc.__class__.__name__},
            },
        )
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "An unexpected internal error occurred.",
                    "correlation_id": correlation_id,
                    "details": {},
                }
            },
        )
