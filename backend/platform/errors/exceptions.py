"""Shared domain and platform exception hierarchy with safe error codes."""

from typing import Any, Optional


class AppError(Exception):
    """Base application error translated into a safe HTTP error response."""

    def __init__(
        self,
        *,
        code: str,
        message: str,
        status_code: int = 500,
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}


class ConfigurationError(AppError):
    """Raised when required environment configuration is missing or invalid."""

    def __init__(self, message: str, details: Optional[dict[str, Any]] = None) -> None:
        super().__init__(
            code="CONFIGURATION_ERROR",
            message=message,
            status_code=500,
            details=details,
        )


class DatabaseUnavailableError(AppError):
    """Raised when the PostgreSQL persistence layer cannot be reached."""

    def __init__(
        self,
        message: str = "Database service is currently unavailable.",
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            code="DATABASE_UNAVAILABLE",
            message=message,
            status_code=503,
            details=details,
        )


class ValidationError(AppError):
    """Raised when domain or request validation fails."""

    def __init__(self, message: str, details: Optional[dict[str, Any]] = None) -> None:
        super().__init__(
            code="VALIDATION_FAILED",
            message=message,
            status_code=422,
            details=details,
        )


class AuthenticationError(AppError):
    """Raised when authentication is missing, invalid, expired, or revoked."""

    def __init__(
        self,
        message: str = "Authentication credentials are missing or invalid.",
        *,
        code: str = "AUTHENTICATION_REQUIRED",
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            status_code=401,
            details=details,
        )


class PermissionDeniedError(AppError):
    """Raised when an authenticated principal lacks permission or tenant access."""

    def __init__(
        self,
        message: str = "You do not have permission to perform this action.",
        *,
        code: str = "PERMISSION_DENIED",
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            status_code=403,
            details=details,
        )


class OrganizationContextRequiredError(AppError):
    """Raised when a tenant-scoped operation lacks an active organization context."""

    def __init__(
        self,
        message: str = "An active organization context is required.",
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            code="ORGANIZATION_CONTEXT_REQUIRED",
            message=message,
            status_code=400,
            details=details,
        )


class ResourceNotFoundError(AppError):
    """Raised when a requested resource does not exist within scope."""

    def __init__(
        self,
        message: str = "Requested resource was not found.",
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            code="RESOURCE_NOT_FOUND",
            message=message,
            status_code=404,
            details=details,
        )


class ConflictError(AppError):
    """Raised when a state invariant or uniqueness rule prevents the operation."""

    def __init__(
        self,
        message: str = "Operation conflicts with existing state.",
        *,
        code: str = "CONFLICT",
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            code=code,
            message=message,
            status_code=409,
            details=details,
        )


class RateLimitedError(AppError):
    """Raised when brute-force or rate limits temporarily block an action."""

    def __init__(
        self,
        message: str = "Too many attempts. Please try again later.",
        details: Optional[dict[str, Any]] = None,
    ) -> None:
        super().__init__(
            code="RATE_LIMITED",
            message=message,
            status_code=429,
            details=details,
        )

