"""Centralized role and permission catalog for MatriX tenant RBAC."""

from enum import StrEnum


class RoleCode(StrEnum):
    """Baseline tenant-level roles defined for P1."""

    OWNER = "owner"
    ADMIN = "admin"
    MANAGER = "manager"
    EMPLOYEE = "employee"


class Permission(StrEnum):
    """Atomic backend-enforced tenant capabilities."""

    ORG_READ = "org.read"
    ORG_UPDATE = "org.update"
    ORG_MEMBERS_READ = "org.members.read"
    ORG_MEMBERS_MANAGE = "org.members.manage"
    ORG_AUDIT_READ = "org.audit.read"


ROLE_PERMISSIONS: dict[RoleCode, frozenset[str]] = {
    RoleCode.OWNER: frozenset(
        {
            Permission.ORG_READ,
            Permission.ORG_UPDATE,
            Permission.ORG_MEMBERS_READ,
            Permission.ORG_MEMBERS_MANAGE,
            Permission.ORG_AUDIT_READ,
        }
    ),
    RoleCode.ADMIN: frozenset(
        {
            Permission.ORG_READ,
            Permission.ORG_UPDATE,
            Permission.ORG_MEMBERS_READ,
            Permission.ORG_MEMBERS_MANAGE,
            Permission.ORG_AUDIT_READ,
        }
    ),
    RoleCode.MANAGER: frozenset(
        {
            Permission.ORG_READ,
            Permission.ORG_MEMBERS_READ,
        }
    ),
    RoleCode.EMPLOYEE: frozenset(
        {
            Permission.ORG_READ,
        }
    ),
}

_ROLE_RANK: dict[str, int] = {
    RoleCode.OWNER: 40,
    RoleCode.ADMIN: 30,
    RoleCode.MANAGER: 20,
    RoleCode.EMPLOYEE: 10,
}


def permissions_for_role(role_code: str) -> frozenset[str]:
    """Return immutable permission set for a known tenant role, or empty set."""
    try:
        role = RoleCode(role_code)
    except ValueError:
        return frozenset()
    return ROLE_PERMISSIONS[role]


def can_assign_role(actor_role: str, target_role: str) -> bool:
    """Prevent privilege escalation: actor cannot grant a role higher than their own."""
    if Permission.ORG_MEMBERS_MANAGE not in permissions_for_role(actor_role):
        return False
    actor_rank = _ROLE_RANK.get(actor_role, 0)
    target_rank = _ROLE_RANK.get(target_role, 999)
    return actor_rank >= target_rank


def can_modify_member(
    actor_role: str,
    target_current_role: str,
    target_new_role: str | None = None,
) -> bool:
    """Enforce that non-owners cannot modify owners or escalate roles above their grant."""
    if Permission.ORG_MEMBERS_MANAGE not in permissions_for_role(actor_role):
        return False
    actor_rank = _ROLE_RANK.get(actor_role, 0)
    current_rank = _ROLE_RANK.get(target_current_role, 999)
    if current_rank > actor_rank:
        return False
    if target_new_role is not None and not can_assign_role(actor_role, target_new_role):
        return False
    return True
