"""Centralized role and permission catalog for MatriX tenant RBAC."""

from enum import StrEnum


class RoleCode(StrEnum):
    """Canonical tenant-level roles defined by MatriX RBAC."""

    OWNER = "owner"
    ADMIN = "admin"
    MANAGER = "manager"
    SUPERVISOR = "supervisor"
    EMPLOYEE = "employee"
    AUDITOR = "auditor"


class Permission(StrEnum):
    """Atomic backend-enforced tenant capabilities."""

    ORG_READ = "org.read"
    ORG_UPDATE = "org.update"
    ORG_MEMBERS_READ = "org.members.read"
    ORG_MEMBERS_MANAGE = "org.members.manage"
    ORG_AUDIT_READ = "org.audit.read"
    TEAM_READ = "org.teams.read"
    TEAM_MANAGE = "org.teams.manage"
    CRM_READ = "crm.records.read"
    CRM_WRITE = "crm.records.write"
    CRM_ASSIGN = "crm.records.assign"
    CRM_ARCHIVE = "crm.records.archive"
    CRM_SCOPE_ORG = "crm.scope.org"
    CRM_SCOPE_TEAM = "crm.scope.team"
    CRM_FIELDS_READ = "crm.fields.read"
    CRM_FIELDS_MANAGE = "crm.fields.manage"
    CRM_DUPLICATE_RULES_READ = "crm.duplicate_rules.read"
    CRM_DUPLICATE_RULES_MANAGE = "crm.duplicate_rules.manage"
    CRM_PIPELINES_READ = "crm.pipelines.read"
    CRM_PIPELINES_MANAGE = "crm.pipelines.manage"


ROLE_PERMISSIONS: dict[RoleCode, frozenset[str]] = {
    RoleCode.OWNER: frozenset(
        {
            Permission.ORG_READ,
            Permission.ORG_UPDATE,
            Permission.ORG_MEMBERS_READ,
            Permission.ORG_MEMBERS_MANAGE,
            Permission.ORG_AUDIT_READ,
            Permission.TEAM_READ,
            Permission.TEAM_MANAGE,
            Permission.CRM_READ,
            Permission.CRM_WRITE,
            Permission.CRM_ASSIGN,
            Permission.CRM_ARCHIVE,
            Permission.CRM_SCOPE_ORG,
            Permission.CRM_SCOPE_TEAM,
            Permission.CRM_FIELDS_READ,
            Permission.CRM_FIELDS_MANAGE,
            Permission.CRM_DUPLICATE_RULES_READ,
            Permission.CRM_DUPLICATE_RULES_MANAGE,
            Permission.CRM_PIPELINES_READ,
            Permission.CRM_PIPELINES_MANAGE,
        }
    ),
    RoleCode.ADMIN: frozenset(
        {
            Permission.ORG_READ,
            Permission.ORG_UPDATE,
            Permission.ORG_MEMBERS_READ,
            Permission.ORG_MEMBERS_MANAGE,
            Permission.ORG_AUDIT_READ,
            Permission.TEAM_READ,
            Permission.TEAM_MANAGE,
            Permission.CRM_READ,
            Permission.CRM_WRITE,
            Permission.CRM_ASSIGN,
            Permission.CRM_ARCHIVE,
            Permission.CRM_SCOPE_ORG,
            Permission.CRM_SCOPE_TEAM,
            Permission.CRM_FIELDS_READ,
            Permission.CRM_FIELDS_MANAGE,
            Permission.CRM_DUPLICATE_RULES_READ,
            Permission.CRM_DUPLICATE_RULES_MANAGE,
            Permission.CRM_PIPELINES_READ,
            Permission.CRM_PIPELINES_MANAGE,
        }
    ),
    RoleCode.MANAGER: frozenset(
        {
            Permission.ORG_READ,
            Permission.ORG_MEMBERS_READ,
            Permission.TEAM_READ,
            Permission.CRM_READ,
            Permission.CRM_WRITE,
            Permission.CRM_ASSIGN,
            Permission.CRM_ARCHIVE,
            Permission.CRM_SCOPE_TEAM,
            Permission.CRM_FIELDS_READ,
            Permission.CRM_PIPELINES_READ,
        }
    ),
    RoleCode.SUPERVISOR: frozenset(
        {
            Permission.ORG_READ,
            Permission.TEAM_READ,
            Permission.CRM_READ,
            Permission.CRM_SCOPE_TEAM,
            Permission.CRM_FIELDS_READ,
            Permission.CRM_PIPELINES_READ,
        }
    ),
    RoleCode.EMPLOYEE: frozenset(
        {
            Permission.ORG_READ,
            Permission.TEAM_READ,
            Permission.CRM_READ,
            Permission.CRM_WRITE,
            Permission.CRM_FIELDS_READ,
            Permission.CRM_PIPELINES_READ,
        }
    ),
    RoleCode.AUDITOR: frozenset(
        {
            Permission.ORG_READ,
            Permission.TEAM_READ,
            Permission.ORG_AUDIT_READ,
            Permission.CRM_READ,
            Permission.CRM_SCOPE_ORG,
            Permission.CRM_SCOPE_TEAM,
            Permission.CRM_FIELDS_READ,
            Permission.CRM_PIPELINES_READ,
        }
    ),
}

_ROLE_RANK: dict[str, int] = {
    RoleCode.OWNER: 40,
    RoleCode.ADMIN: 30,
    RoleCode.MANAGER: 20,
    RoleCode.SUPERVISOR: 15,
    RoleCode.EMPLOYEE: 10,
    RoleCode.AUDITOR: 10,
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
