"""Restricted platform-level service isolated from tenant business data."""

from dataclasses import dataclass

from sqlalchemy.orm import Session

from backend.modules.identity_access.adapters.repositories import SqlAlchemyUserRepository
from backend.modules.organization.adapters.repositories import (
    SqlAlchemyOrganizationRepository,
)


@dataclass(frozen=True, slots=True)
class PlatformOverviewResult:
    total_users: int
    total_organizations: int


class PlatformAdminService:
    """Provides non-content operational metrics strictly for Platform Super Admins."""

    def __init__(self, session: Session) -> None:
        self._users = SqlAlchemyUserRepository(session)
        self._orgs = SqlAlchemyOrganizationRepository(session)

    def get_overview(self) -> PlatformOverviewResult:
        return PlatformOverviewResult(
            total_users=self._users.count_users(),
            total_organizations=self._orgs.count_organizations(),
        )
