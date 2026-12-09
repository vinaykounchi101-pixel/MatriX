"""Slice 2A: fix composite FK ON DELETE actions and add Lead active email uniqueness.

Revision ID: 20261209_0006
Revises: 20261209_0005
Create Date: 2026-12-09 23:05:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261209_0006"
down_revision: Union[str, Sequence[str], None] = "20261209_0005"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _replace_composite_fk(
    *,
    table_name: str,
    constraint_name: str,
    referred_table: str,
    local_cols: list[str],
    remote_cols: list[str],
    ondelete: str,
) -> None:
    op.drop_constraint(constraint_name, table_name, type_="foreignkey")
    op.create_foreign_key(
        constraint_name,
        table_name,
        referred_table,
        local_cols,
        remote_cols,
        ondelete=ondelete,
    )


def upgrade() -> None:
    # Avoid composite ON DELETE SET NULL attempting to null NOT NULL organization_id in PostgreSQL.
    _replace_composite_fk(
        table_name="accounts",
        constraint_name="fk_accounts_org_owner_membership",
        referred_table="organization_memberships",
        local_cols=["organization_id", "owner_membership_id"],
        remote_cols=["organization_id", "id"],
        ondelete="NO ACTION",
    )
    _replace_composite_fk(
        table_name="contacts",
        constraint_name="fk_contacts_org_owner_membership",
        referred_table="organization_memberships",
        local_cols=["organization_id", "owner_membership_id"],
        remote_cols=["organization_id", "id"],
        ondelete="NO ACTION",
    )
    _replace_composite_fk(
        table_name="leads",
        constraint_name="fk_leads_org_owner_membership",
        referred_table="organization_memberships",
        local_cols=["organization_id", "owner_membership_id"],
        remote_cols=["organization_id", "id"],
        ondelete="NO ACTION",
    )
    _replace_composite_fk(
        table_name="leads",
        constraint_name="fk_leads_org_assigned_team",
        referred_table="teams",
        local_cols=["organization_id", "assigned_team_id"],
        remote_cols=["organization_id", "id"],
        ondelete="NO ACTION",
    )

    op.create_index(
        "ix_leads_org_active_email",
        "leads",
        ["organization_id", "email"],
        unique=True,
        sqlite_where=sa.text("email IS NOT NULL AND status = 'active'"),
        postgresql_where=sa.text("email IS NOT NULL AND status = 'active'"),
    )


def downgrade() -> None:
    op.drop_index("ix_leads_org_active_email", table_name="leads")
    _replace_composite_fk(
        table_name="leads",
        constraint_name="fk_leads_org_assigned_team",
        referred_table="teams",
        local_cols=["organization_id", "assigned_team_id"],
        remote_cols=["organization_id", "id"],
        ondelete="SET NULL",
    )
    _replace_composite_fk(
        table_name="leads",
        constraint_name="fk_leads_org_owner_membership",
        referred_table="organization_memberships",
        local_cols=["organization_id", "owner_membership_id"],
        remote_cols=["organization_id", "id"],
        ondelete="SET NULL",
    )
    _replace_composite_fk(
        table_name="contacts",
        constraint_name="fk_contacts_org_owner_membership",
        referred_table="organization_memberships",
        local_cols=["organization_id", "owner_membership_id"],
        remote_cols=["organization_id", "id"],
        ondelete="SET NULL",
    )
    _replace_composite_fk(
        table_name="accounts",
        constraint_name="fk_accounts_org_owner_membership",
        referred_table="organization_memberships",
        local_cols=["organization_id", "owner_membership_id"],
        remote_cols=["organization_id", "id"],
        ondelete="SET NULL",
    )
