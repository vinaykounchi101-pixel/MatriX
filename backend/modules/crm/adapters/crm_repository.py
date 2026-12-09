"""Tenant-scoped SQLAlchemy repository for Accounts, Contacts, and Account-Contacts."""

from __future__ import annotations

from datetime import date
from typing import Any, Optional

from sqlalchemy import and_, func, or_, select
from sqlalchemy.orm import Session

from backend.modules.crm.adapters.models import (
    AccountContactModel,
    AccountModel,
    ContactModel,
    LeadModel,
)
from backend.platform.context import TenantContext
from backend.platform.persistence.tenant_guard import TenantScopedRepository


class SqlAlchemyCrmRepository(TenantScopedRepository):
    """Repository enforcing fail-closed tenant scoping on core CRM entities."""

    def __init__(self, session: Session) -> None:
        self._session = session

    # ---- Accounts ----

    def create_account(
        self,
        tenant_context: TenantContext,
        *,
        name: str,
        normalized_name: str,
        account_type: str,
        entity_type: str,
        industry: Optional[str],
        website: Optional[str],
        email: Optional[str],
        phone: Optional[str],
        description: Optional[str],
        billing_address: Optional[dict[str, Any]],
        shipping_address: Optional[dict[str, Any]],
        owner_membership_id: Optional[str],
        created_by_user_id: str,
    ) -> AccountModel:
        org_id = self.require_organization_id(tenant_context)
        account = AccountModel(
            organization_id=org_id,
            name=name,
            normalized_name=normalized_name,
            account_type=account_type,
            entity_type=entity_type,
            industry=industry,
            website=website,
            email=email,
            phone=phone,
            description=description,
            billing_address=billing_address,
            shipping_address=shipping_address,
            owner_membership_id=owner_membership_id,
            status="active",
            created_by_user_id=created_by_user_id,
        )
        self._session.add(account)
        return account

    def get_account_by_id(
        self, tenant_context: TenantContext, account_id: str
    ) -> Optional[AccountModel]:
        org_id = self.require_organization_id(tenant_context)
        stmt = select(AccountModel).where(
            AccountModel.organization_id == org_id,
            AccountModel.id == account_id,
        )
        return self._session.scalar(stmt)

    def get_active_account_by_normalized_name(
        self,
        tenant_context: TenantContext,
        normalized_name: str,
        *,
        exclude_id: Optional[str] = None,
    ) -> Optional[AccountModel]:
        org_id = self.require_organization_id(tenant_context)
        conditions = [
            AccountModel.organization_id == org_id,
            AccountModel.normalized_name == normalized_name,
            AccountModel.status == "active",
        ]
        if exclude_id is not None:
            conditions.append(AccountModel.id != exclude_id)
        stmt = select(AccountModel).where(and_(*conditions))
        return self._session.scalar(stmt)

    def list_accounts(
        self,
        tenant_context: TenantContext,
        *,
        status: Optional[str] = "active",
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[AccountModel], int]:
        org_id = self.require_organization_id(tenant_context)
        conditions = [AccountModel.organization_id == org_id]
        if status and status != "all":
            conditions.append(AccountModel.status == status)
        if search:
            pattern = f"%{search.strip().lower()}%"
            conditions.append(
                or_(
                    func.lower(AccountModel.name).like(pattern),
                    func.lower(func.coalesce(AccountModel.email, "")).like(pattern),
                    func.lower(func.coalesce(AccountModel.industry, "")).like(pattern),
                )
            )

        count_stmt = select(func.count()).select_from(AccountModel).where(and_(*conditions))
        total = int(self._session.scalar(count_stmt) or 0)

        stmt = (
            select(AccountModel)
            .where(and_(*conditions))
            .order_by(AccountModel.created_at.desc(), AccountModel.name.asc())
            .limit(limit)
            .offset(offset)
        )
        items = list(self._session.scalars(stmt).all())
        return items, total

    # ---- Contacts ----

    def create_contact(
        self,
        tenant_context: TenantContext,
        *,
        first_name: str,
        last_name: Optional[str],
        display_name: str,
        email: Optional[str],
        phone: Optional[str],
        normalized_phone: Optional[str],
        alternate_phone: Optional[str],
        description: Optional[str],
        owner_membership_id: Optional[str],
        created_by_user_id: str,
    ) -> ContactModel:
        org_id = self.require_organization_id(tenant_context)
        contact = ContactModel(
            organization_id=org_id,
            first_name=first_name,
            last_name=last_name,
            display_name=display_name,
            email=email,
            phone=phone,
            normalized_phone=normalized_phone,
            alternate_phone=alternate_phone,
            description=description,
            owner_membership_id=owner_membership_id,
            status="active",
            created_by_user_id=created_by_user_id,
        )
        self._session.add(contact)
        return contact

    def get_contact_by_id(
        self, tenant_context: TenantContext, contact_id: str
    ) -> Optional[ContactModel]:
        org_id = self.require_organization_id(tenant_context)
        stmt = select(ContactModel).where(
            ContactModel.organization_id == org_id,
            ContactModel.id == contact_id,
        )
        return self._session.scalar(stmt)

    def get_active_contact_by_email(
        self,
        tenant_context: TenantContext,
        email: str,
        *,
        exclude_id: Optional[str] = None,
    ) -> Optional[ContactModel]:
        org_id = self.require_organization_id(tenant_context)
        conditions = [
            ContactModel.organization_id == org_id,
            ContactModel.email == email.strip().lower(),
            ContactModel.status == "active",
        ]
        if exclude_id is not None:
            conditions.append(ContactModel.id != exclude_id)
        stmt = select(ContactModel).where(and_(*conditions))
        return self._session.scalar(stmt)

    def get_active_contact_by_normalized_phone(
        self,
        tenant_context: TenantContext,
        normalized_phone: str,
        *,
        exclude_id: Optional[str] = None,
    ) -> Optional[ContactModel]:
        org_id = self.require_organization_id(tenant_context)
        conditions = [
            ContactModel.organization_id == org_id,
            ContactModel.normalized_phone == normalized_phone,
            ContactModel.status == "active",
        ]
        if exclude_id is not None:
            conditions.append(ContactModel.id != exclude_id)
        stmt = select(ContactModel).where(and_(*conditions))
        return self._session.scalar(stmt)

    def list_contacts(
        self,
        tenant_context: TenantContext,
        *,
        status: Optional[str] = "active",
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[ContactModel], int]:
        org_id = self.require_organization_id(tenant_context)
        conditions = [ContactModel.organization_id == org_id]
        if status and status != "all":
            conditions.append(ContactModel.status == status)
        if search:
            pattern = f"%{search.strip().lower()}%"
            conditions.append(
                or_(
                    func.lower(ContactModel.display_name).like(pattern),
                    func.lower(ContactModel.first_name).like(pattern),
                    func.lower(func.coalesce(ContactModel.last_name, "")).like(pattern),
                    func.lower(func.coalesce(ContactModel.email, "")).like(pattern),
                    func.lower(func.coalesce(ContactModel.phone, "")).like(pattern),
                )
            )

        count_stmt = select(func.count()).select_from(ContactModel).where(and_(*conditions))
        total = int(self._session.scalar(count_stmt) or 0)

        stmt = (
            select(ContactModel)
            .where(and_(*conditions))
            .order_by(ContactModel.created_at.desc(), ContactModel.display_name.asc())
            .limit(limit)
            .offset(offset)
        )
        items = list(self._session.scalars(stmt).all())
        return items, total

    # ---- Account-Contact Relationships ----

    def create_account_contact(
        self,
        tenant_context: TenantContext,
        *,
        account_id: str,
        contact_id: str,
        job_title: Optional[str],
        department: Optional[str],
        relationship_type: str,
        is_primary: bool,
        start_date: Optional[date],
        end_date: Optional[date],
    ) -> AccountContactModel:
        org_id = self.require_organization_id(tenant_context)
        rel = AccountContactModel(
            organization_id=org_id,
            account_id=account_id,
            contact_id=contact_id,
            job_title=job_title,
            department=department,
            relationship_type=relationship_type,
            is_primary=is_primary,
            start_date=start_date,
            end_date=end_date,
            status="active",
        )
        self._session.add(rel)
        return rel

    def get_account_contact_by_id(
        self,
        tenant_context: TenantContext,
        *,
        account_id: str,
        relationship_id: str,
    ) -> Optional[AccountContactModel]:
        org_id = self.require_organization_id(tenant_context)
        stmt = select(AccountContactModel).where(
            AccountContactModel.organization_id == org_id,
            AccountContactModel.account_id == account_id,
            AccountContactModel.id == relationship_id,
        )
        return self._session.scalar(stmt)

    def get_active_account_contact_pair(
        self,
        tenant_context: TenantContext,
        *,
        account_id: str,
        contact_id: str,
    ) -> Optional[AccountContactModel]:
        org_id = self.require_organization_id(tenant_context)
        stmt = select(AccountContactModel).where(
            AccountContactModel.organization_id == org_id,
            AccountContactModel.account_id == account_id,
            AccountContactModel.contact_id == contact_id,
            AccountContactModel.status == "active",
        )
        return self._session.scalar(stmt)

    def get_active_primary_for_account(
        self,
        tenant_context: TenantContext,
        *,
        account_id: str,
        exclude_relationship_id: Optional[str] = None,
    ) -> Optional[AccountContactModel]:
        org_id = self.require_organization_id(tenant_context)
        conditions = [
            AccountContactModel.organization_id == org_id,
            AccountContactModel.account_id == account_id,
            AccountContactModel.status == "active",
            AccountContactModel.is_primary.is_(True),
        ]
        if exclude_relationship_id is not None:
            conditions.append(AccountContactModel.id != exclude_relationship_id)
        stmt = select(AccountContactModel).where(and_(*conditions))
        return self._session.scalar(stmt)

    def list_contacts_for_account(
        self,
        tenant_context: TenantContext,
        *,
        account_id: str,
        include_ended: bool = False,
    ) -> list[tuple[AccountContactModel, ContactModel]]:
        org_id = self.require_organization_id(tenant_context)
        conditions = [
            AccountContactModel.organization_id == org_id,
            AccountContactModel.account_id == account_id,
        ]
        if not include_ended:
            conditions.append(AccountContactModel.status == "active")
        stmt = (
            select(AccountContactModel, ContactModel)
            .join(
                ContactModel,
                and_(
                    ContactModel.organization_id == AccountContactModel.organization_id,
                    ContactModel.id == AccountContactModel.contact_id,
                ),
            )
            .where(and_(*conditions))
            .order_by(
                AccountContactModel.is_primary.desc(),
                AccountContactModel.created_at.asc(),
            )
        )
        return list(self._session.execute(stmt).all())

    def list_accounts_for_contact(
        self,
        tenant_context: TenantContext,
        *,
        contact_id: str,
        include_ended: bool = False,
    ) -> list[tuple[AccountContactModel, AccountModel]]:
        org_id = self.require_organization_id(tenant_context)
        conditions = [
            AccountContactModel.organization_id == org_id,
            AccountContactModel.contact_id == contact_id,
        ]
        if not include_ended:
            conditions.append(AccountContactModel.status == "active")
        stmt = (
            select(AccountContactModel, AccountModel)
            .join(
                AccountModel,
                and_(
                    AccountModel.organization_id == AccountContactModel.organization_id,
                    AccountModel.id == AccountContactModel.account_id,
                ),
            )
            .where(and_(*conditions))
            .order_by(
                AccountContactModel.is_primary.desc(),
                AccountContactModel.created_at.asc(),
            )
        )
        return list(self._session.execute(stmt).all())

    # ---- Leads ----

    def create_lead(
        self,
        tenant_context: TenantContext,
        *,
        first_name: str,
        last_name: Optional[str],
        display_name: str,
        company_name: Optional[str],
        email: Optional[str],
        phone: Optional[str],
        normalized_phone: Optional[str],
        alternate_phone: Optional[str],
        website: Optional[str],
        industry: Optional[str],
        source: Optional[str],
        lead_status: str,
        description: Optional[str],
        owner_membership_id: Optional[str],
        assigned_team_id: Optional[str],
        created_by_user_id: str,
    ) -> LeadModel:
        org_id = self.require_organization_id(tenant_context)
        lead = LeadModel(
            organization_id=org_id,
            first_name=first_name,
            last_name=last_name,
            display_name=display_name,
            company_name=company_name,
            email=email,
            phone=phone,
            normalized_phone=normalized_phone,
            alternate_phone=alternate_phone,
            website=website,
            industry=industry,
            source=source,
            lead_status=lead_status,
            description=description,
            owner_membership_id=owner_membership_id,
            assigned_team_id=assigned_team_id,
            status="active",
            created_by_user_id=created_by_user_id,
        )
        self._session.add(lead)
        return lead

    def get_lead_by_id(
        self, tenant_context: TenantContext, lead_id: str
    ) -> Optional[LeadModel]:
        org_id = self.require_organization_id(tenant_context)
        stmt = select(LeadModel).where(
            LeadModel.organization_id == org_id,
            LeadModel.id == lead_id,
        )
        return self._session.scalar(stmt)

    def get_active_lead_by_email(
        self,
        tenant_context: TenantContext,
        email: str,
        *,
        exclude_id: Optional[str] = None,
    ) -> Optional[LeadModel]:
        org_id = self.require_organization_id(tenant_context)
        conditions = [
            LeadModel.organization_id == org_id,
            LeadModel.email == email.strip().lower(),
            LeadModel.status == "active",
        ]
        if exclude_id is not None:
            conditions.append(LeadModel.id != exclude_id)
        stmt = select(LeadModel).where(and_(*conditions))
        return self._session.scalar(stmt)

    def get_active_lead_by_normalized_phone(
        self,
        tenant_context: TenantContext,
        normalized_phone: str,
        *,
        exclude_id: Optional[str] = None,
    ) -> Optional[LeadModel]:
        org_id = self.require_organization_id(tenant_context)
        conditions = [
            LeadModel.organization_id == org_id,
            LeadModel.normalized_phone == normalized_phone,
            LeadModel.status == "active",
        ]
        if exclude_id is not None:
            conditions.append(LeadModel.id != exclude_id)
        stmt = select(LeadModel).where(and_(*conditions))
        return self._session.scalar(stmt)

    def list_leads(
        self,
        tenant_context: TenantContext,
        *,
        status: Optional[str] = "active",
        lead_status: Optional[str] = None,
        source: Optional[str] = None,
        owner_membership_id: Optional[str] = None,
        assigned_team_id: Optional[str] = None,
        unrestricted_scope: bool = True,
        team_scope_only: bool = False,
        actor_membership_id: Optional[str] = None,
        visible_owner_membership_ids: Optional[set[str]] = None,
        visible_team_ids: Optional[set[str]] = None,
        search: Optional[str] = None,
        limit: int = 50,
        offset: int = 0,
    ) -> tuple[list[LeadModel], int]:
        org_id = self.require_organization_id(tenant_context)
        conditions = [LeadModel.organization_id == org_id]

        if not unrestricted_scope:
            owner_ids = visible_owner_membership_ids or set()
            team_ids = visible_team_ids or set()
            scope_clauses = []
            if team_scope_only:
                if owner_ids:
                    scope_clauses.append(
                        and_(
                            LeadModel.assigned_team_id.is_(None),
                            LeadModel.owner_membership_id.in_(owner_ids),
                        )
                    )
                if team_ids:
                    scope_clauses.append(LeadModel.assigned_team_id.in_(team_ids))
            else:
                if actor_membership_id:
                    scope_clauses.append(LeadModel.owner_membership_id == actor_membership_id)
                if team_ids:
                    scope_clauses.append(
                        and_(
                            LeadModel.assigned_team_id.in_(team_ids),
                            LeadModel.owner_membership_id.is_(None),
                        )
                    )
            if not scope_clauses:
                return [], 0
            conditions.append(or_(*scope_clauses))

        if status and status != "all":
            conditions.append(LeadModel.status == status)
        if lead_status:
            conditions.append(LeadModel.lead_status == lead_status)
        if source:
            conditions.append(func.lower(func.coalesce(LeadModel.source, "")) == source.strip().lower())
        if owner_membership_id:
            conditions.append(LeadModel.owner_membership_id == owner_membership_id)
        if assigned_team_id:
            conditions.append(LeadModel.assigned_team_id == assigned_team_id)
        if search:
            pattern = f"%{search.strip().lower()}%"
            conditions.append(
                or_(
                    func.lower(LeadModel.display_name).like(pattern),
                    func.lower(LeadModel.first_name).like(pattern),
                    func.lower(func.coalesce(LeadModel.last_name, "")).like(pattern),
                    func.lower(func.coalesce(LeadModel.company_name, "")).like(pattern),
                    func.lower(func.coalesce(LeadModel.email, "")).like(pattern),
                    func.lower(func.coalesce(LeadModel.phone, "")).like(pattern),
                )
            )

        count_stmt = select(func.count()).select_from(LeadModel).where(and_(*conditions))
        total = int(self._session.scalar(count_stmt) or 0)

        stmt = (
            select(LeadModel)
            .where(and_(*conditions))
            .order_by(LeadModel.created_at.desc(), LeadModel.display_name.asc())
            .limit(limit)
            .offset(offset)
        )
        items = list(self._session.scalars(stmt).all())
        return items, total
