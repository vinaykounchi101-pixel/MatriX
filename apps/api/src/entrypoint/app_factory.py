"""FastAPI application factory wiring configuration, logging, persistence, and routes."""

from contextlib import asynccontextmanager
from typing import AsyncIterator, Optional

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.modules.identity_access.domain.tokens import JwtAccessTokenService
from backend.platform.observability.logging import configure_logging, get_logger
from backend.platform.persistence.database import DatabaseConfig, create_session_manager
from src.config.settings import Settings, load_settings
from src.middleware.correlation import CorrelationIdMiddleware
from src.middleware.error_handling import register_error_handlers
from src.routes.v1 import api_v1_router


def create_app(
    settings: Optional[Settings] = None,
    *,
    init_db: bool = True,
) -> FastAPI:
    """Create and configure the MatriX FastAPI application."""
    resolved_settings = settings if settings is not None else load_settings()
    configure_logging(resolved_settings.LOG_LEVEL)
    logger = get_logger("matrix.api.entrypoint")

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        logger.info(
            "Starting MatriX API",
            extra={"extra_fields": {"environment": resolved_settings.APP_ENV}},
        )
        if init_db:
            db_config = DatabaseConfig(
                database_url=resolved_settings.DATABASE_URL,
                pool_size=resolved_settings.DB_POOL_SIZE,
                max_overflow=resolved_settings.DB_MAX_OVERFLOW,
                pool_timeout=resolved_settings.DB_POOL_TIMEOUT,
                connect_timeout=resolved_settings.DB_CONNECT_TIMEOUT,
                echo=resolved_settings.DB_ECHO,
            )
            app.state.db_session_manager = create_session_manager(db_config)
        else:
            if not hasattr(app.state, "db_session_manager"):
                app.state.db_session_manager = None
        try:
            yield
        finally:
            manager = getattr(app.state, "db_session_manager", None)
            if manager is not None:
                manager.dispose()
            logger.info("Stopped MatriX API")

    app = FastAPI(
        title=resolved_settings.APP_NAME,
        version="0.1.0",
        debug=resolved_settings.APP_DEBUG,
        docs_url=f"{resolved_settings.API_V1_PREFIX}/docs",
        openapi_url=f"{resolved_settings.API_V1_PREFIX}/openapi.json",
        lifespan=lifespan,
    )
    app.state.settings = resolved_settings
    app.state.token_service = JwtAccessTokenService(
        secret_key=resolved_settings.JWT_SECRET_KEY,
        algorithm=resolved_settings.JWT_ALGORITHM,
        issuer=resolved_settings.JWT_ISSUER,
        audience=resolved_settings.JWT_AUDIENCE,
        expire_minutes=resolved_settings.ACCESS_TOKEN_EXPIRE_MINUTES,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=resolved_settings.CORS_ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "X-Correlation-ID",
            "X-CSRF-Token",
            "X-Organization-ID",
        ],
        expose_headers=["X-Correlation-ID"],
    )
    app.add_middleware(CorrelationIdMiddleware)
    register_error_handlers(app)

    app.include_router(api_v1_router, prefix=resolved_settings.API_V1_PREFIX)
    return app

