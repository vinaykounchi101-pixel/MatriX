"""Port definitions for platform operational health checks."""

from typing import Optional, Protocol


class DatabaseHealthPort(Protocol):
    """Abstract interface for checking database readiness."""

    def ping(self) -> tuple[bool, Optional[str]]:
        """Return (is_healthy, safe_error_category)."""
        ...

