"""Thin HTTP health and readiness routes delegating to HealthService."""

from fastapi import APIRouter, Depends, Request

from backend.modules.platform_operations.adapters import SqlAlchemyHealthAdapter
from backend.modules.platform_operations.application import HealthService
from src.request_validation.health_params import HealthQueryParams
from src.response_mapping import ErrorEnvelope, HealthResponse, ReadinessResponse

router = APIRouter(tags=["Health"])


def get_health_service(request: Request) -> HealthService:
    settings = request.app.state.settings
    session_manager = getattr(request.app.state, "db_session_manager", None)
    db_adapter = (
        SqlAlchemyHealthAdapter(session_manager)
        if session_manager is not None
        else None
    )
    return HealthService(
        service_name=settings.APP_NAME,
        environment=settings.APP_ENV,
        database_health=db_adapter,
    )


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Service liveness probe",
)
async def get_health(
    query: HealthQueryParams = Depends(),
    health_service: HealthService = Depends(get_health_service),
) -> HealthResponse:
    result = health_service.get_liveness()
    return HealthResponse(
        status=result.status,
        service=result.service,
        environment=result.environment,
        timestamp=result.timestamp,
        api_version="v1" if query.verbose else None,
    )


@router.get(
    "/ready",
    response_model=ReadinessResponse,
    responses={503: {"model": ErrorEnvelope}},
    summary="Service and PostgreSQL readiness probe",
)
async def get_readiness(
    health_service: HealthService = Depends(get_health_service),
) -> ReadinessResponse:
    result = health_service.check_readiness()
    return ReadinessResponse(
        status=result.status,
        database=result.database,
        timestamp=result.timestamp,
    )

