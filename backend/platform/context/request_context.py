"""Typed request and tenant execution context primitives for MatriX."""

from dataclasses import dataclass, field
from typing import Optional


@dataclass(frozen=True, slots=True)
class TenantContext:
    """Validated organization scope carried by tenant-owned operations."""

    organization_id: str
    membership_id: Optional[str] = None
    role_code: Optional[str] = None
    permissions: frozenset[str] = field(default_factory=frozenset)

    def has_permission(self, permission: str) -> bool:
        """Check whether the validated membership grants the given permission."""
        return permission in self.permissions


@dataclass(frozen=True, slots=True)
class RequestContext:
    """Execution context propagated across API handlers, services, and data access."""

    correlation_id: str
    tenant: Optional[TenantContext] = None
    actor_id: Optional[str] = None
    is_platform_super_admin: bool = False

    def require_actor_id(self) -> str:
        """Fail closed when an authenticated actor ID is missing."""
        if not self.actor_id:
            raise ValueError("Authenticated actor context is required.")
        return self.actor_id

    def require_tenant_id(self) -> str:
        """Fail closed when a tenant-scoped operation lacks validated organization context."""
        if self.tenant is None or not self.tenant.organization_id:
            raise ValueError("Validated organization context is required.")
        return self.tenant.organization_id

    def require_tenant(self) -> TenantContext:
        """Return validated TenantContext or fail closed."""
        if self.tenant is None or not self.tenant.organization_id:
            raise ValueError("Validated organization context is required.")
        return self.tenant

