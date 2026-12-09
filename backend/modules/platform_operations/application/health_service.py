"""Application service for P0 liveness and database readiness reporting."""

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional

from backend.modules.platform_operations.ports.health_port import DatabaseHealthPort
from backend.platform.errors.exceptions import DatabaseUnavailableError


@dataclass(frozen=True, slots=True)
class HealthStatusResult:
    status: str
    service: str
    environment: str
    timestamp: str


@dataclass(frozen=True, slots=True)
class ReadinessStatusResult:
    status: str
    database: str
    timestamp: str
    reason: Optional[str] = None


class HealthService:
    """Orchestrates liveness and PostgreSQL readiness checks."""

    def __init__(
        self,
        *,
        service_name: str,
        environment: str,
        database_health: Optional[DatabaseHealthPort] = None,
    ) -> None:
        self._service_name = service_name
        self._environment = environment
        self._database_health = database_health

    def get_liveness(self) -> HealthStatusResult:
        return HealthStatusResult(
            status="ok",
            service=self._service_name,
            environment=self._environment,
            timestamp=datetime.now(timezone.utc).isoformat(),
        )

    def check_readiness(self) -> ReadinessStatusResult:
        if self._database_health is None:
            raise DatabaseUnavailableError(
                message="Database connection manager is not configured.",
                details={"database": "unconfigured"},
            )
        ok, error_type = self._database_health.ping()
        if not ok:
            raise DatabaseUnavailableError(
                message="PostgreSQL database connectivity check failed.",
                details={"database": "unavailable", "error_type": error_type or "unknown"},
            )
        return ReadinessStatusResult(
            status="ready",
            database="connected",
            timestamp=datetime.now(timezone.utc).isoformat(),
        )

