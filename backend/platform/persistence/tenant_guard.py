"""Centralized tenant-scoped query guard for repository operations."""

from backend.platform.context.request_context import TenantContext
from backend.platform.errors.exceptions import OrganizationContextRequiredError


class TenantScopedRepository:
    """Base guard ensuring repositories never execute unscoped tenant-owned queries."""

    @staticmethod
    def require_organization_id(tenant_context: TenantContext | None) -> str:
        """Fail closed if a validated TenantContext with organization_id is missing."""
        if tenant_context is None or not tenant_context.organization_id:
            raise OrganizationContextRequiredError(
                "A validated organization context is required for tenant-scoped data access."
            )
        return tenant_context.organization_id
