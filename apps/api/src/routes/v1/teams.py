"""Thin HTTP routes for tenant-scoped teams and team memberships."""

from fastapi import APIRouter, Depends, Query, Request, status
from sqlalchemy.orm import Session

from backend.modules.organization.application.team_service import TeamService
from backend.platform.authorization import Permission
from backend.platform.context import TenantContext
from src.middleware.auth import (
    AuthenticatedPrincipal,
    get_authenticated_principal,
    get_correlation_id,
    get_db_session,
    require_permission,
)
from src.request_validation.team_schemas import (
    AddTeamMemberRequest,
    CreateTeamRequest,
    UpdateTeamRequest,
)
from src.response_mapping.team_schemas import TeamMemberResponse, TeamResponse

router = APIRouter(prefix="/teams", tags=["Teams"])


def _to_team_response(team) -> TeamResponse:
    return TeamResponse(
        id=team.id,
        organization_id=team.organization_id,
        name=team.name,
        description=team.description,
        status=team.status,
        created_at=team.created_at,
        updated_at=team.updated_at,
    )


def _to_team_member_response(tm, org_member, user) -> TeamMemberResponse:
    return TeamMemberResponse(
        team_membership_id=tm.id,
        team_id=tm.team_id,
        organization_id=tm.organization_id,
        membership_id=tm.membership_id,
        user_id=user.id,
        email=user.email,
        full_name=user.full_name,
        role_code=org_member.role_code,
        status=tm.status,
        joined_at=tm.joined_at,
        removed_at=tm.removed_at,
    )


@router.post(
    "",
    response_model=TeamResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a tenant-scoped team",
)
def create_team(
    payload: CreateTeamRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.TEAM_MANAGE)),
    session: Session = Depends(get_db_session),
) -> TeamResponse:
    team = TeamService(session).create_team(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        name=payload.name,
        description=payload.description,
    )
    return _to_team_response(team)


@router.get(
    "",
    response_model=list[TeamResponse],
    summary="List teams in the active organization",
)
def list_teams(
    include_inactive: bool = Query(default=False),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.TEAM_READ)),
    session: Session = Depends(get_db_session),
) -> list[TeamResponse]:
    teams = TeamService(session).list_teams(
        tenant_ctx, include_inactive=include_inactive
    )
    return [_to_team_response(t) for t in teams]


@router.get(
    "/{team_id}",
    response_model=TeamResponse,
    summary="Get a team by ID within the active organization",
)
def get_team(
    team_id: str,
    tenant_ctx: TenantContext = Depends(require_permission(Permission.TEAM_READ)),
    session: Session = Depends(get_db_session),
) -> TeamResponse:
    team = TeamService(session).get_team(tenant_ctx, team_id=team_id)
    return _to_team_response(team)


@router.patch(
    "/{team_id}",
    response_model=TeamResponse,
    summary="Update a team within the active organization",
)
def update_team(
    team_id: str,
    payload: UpdateTeamRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.TEAM_MANAGE)),
    session: Session = Depends(get_db_session),
) -> TeamResponse:
    team = TeamService(session).update_team(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        team_id=team_id,
        name=payload.name,
        description=payload.description,
        status=payload.status,
    )
    return _to_team_response(team)


@router.get(
    "/{team_id}/members",
    response_model=list[TeamMemberResponse],
    summary="List members of a team (optionally including removal history)",
)
def list_team_members(
    team_id: str,
    include_removed: bool = Query(default=False),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.TEAM_READ)),
    session: Session = Depends(get_db_session),
) -> list[TeamMemberResponse]:
    rows = TeamService(session).list_team_members(
        tenant_ctx, team_id=team_id, include_removed=include_removed
    )
    return [_to_team_member_response(tm, org_m, user) for tm, org_m, user in rows]


@router.post(
    "/{team_id}/members",
    response_model=TeamMemberResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Assign an active organization member to a team",
)
def add_team_member(
    team_id: str,
    payload: AddTeamMemberRequest,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.TEAM_MANAGE)),
    session: Session = Depends(get_db_session),
) -> TeamMemberResponse:
    tm, org_m, user = TeamService(session).add_member(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        team_id=team_id,
        membership_id=payload.membership_id,
    )
    return _to_team_member_response(tm, org_m, user)


@router.delete(
    "/{team_id}/members/{membership_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Remove a member from a team while retaining membership history",
)
def remove_team_member(
    team_id: str,
    membership_id: str,
    request: Request,
    principal: AuthenticatedPrincipal = Depends(get_authenticated_principal),
    tenant_ctx: TenantContext = Depends(require_permission(Permission.TEAM_MANAGE)),
    session: Session = Depends(get_db_session),
) -> None:
    TeamService(session).remove_member(
        tenant_ctx,
        actor_user_id=principal.user.id,
        correlation_id=get_correlation_id(request),
        team_id=team_id,
        membership_id=membership_id,
    )
