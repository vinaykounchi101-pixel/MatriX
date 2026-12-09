"""Slice 2: leads table and custom_field_values lead target foreign key.

Revision ID: 20261209_0005
Revises: 20261209_0004
Create Date: 2026-12-09 22:45:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261209_0005"
down_revision: Union[str, Sequence[str], None] = "20261209_0004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "leads",
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("first_name", sa.String(length=120), nullable=False),
        sa.Column("last_name", sa.String(length=120), nullable=True),
        sa.Column("display_name", sa.String(length=250), nullable=False),
        sa.Column("company_name", sa.String(length=200), nullable=True),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("phone", sa.String(length=40), nullable=True),
        sa.Column("alternate_phone", sa.String(length=40), nullable=True),
        sa.Column("website", sa.String(length=500), nullable=True),
        sa.Column("industry", sa.String(length=100), nullable=True),
        sa.Column("source", sa.String(length=64), nullable=True),
        sa.Column(
            "lead_status",
            sa.String(length=32),
            server_default="new",
            nullable=False,
        ),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("owner_membership_id", sa.Uuid(as_uuid=False), nullable=True),
        sa.Column("assigned_team_id", sa.Uuid(as_uuid=False), nullable=True),
        sa.Column(
            "status", sa.String(length=32), server_default="active", nullable=False
        ),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_by_user_id", sa.Uuid(as_uuid=False), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["created_by_user_id"],
            ["users.id"],
            name=op.f("fk_leads_created_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_leads_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "assigned_team_id"],
            ["teams.organization_id", "teams.id"],
            name="fk_leads_org_assigned_team",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "owner_membership_id"],
            ["organization_memberships.organization_id", "organization_memberships.id"],
            name="fk_leads_org_owner_membership",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_leads")),
        sa.UniqueConstraint("organization_id", "id", name="uq_leads_org_id"),
    )
    op.create_index(
        "ix_leads_org_lead_status",
        "leads",
        ["organization_id", "lead_status"],
        unique=False,
    )
    op.create_index(
        "ix_leads_org_owner",
        "leads",
        ["organization_id", "owner_membership_id"],
        unique=False,
    )
    op.create_index(
        "ix_leads_org_status_created",
        "leads",
        ["organization_id", "status", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_leads_org_team",
        "leads",
        ["organization_id", "assigned_team_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_leads_assigned_team_id"),
        "leads",
        ["assigned_team_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_leads_organization_id"),
        "leads",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_leads_owner_membership_id"),
        "leads",
        ["owner_membership_id"],
        unique=False,
    )

    op.add_column(
        "custom_field_values",
        sa.Column("lead_id", sa.Uuid(as_uuid=False), nullable=True),
    )
    op.create_index(
        op.f("ix_custom_field_values_lead_id"),
        "custom_field_values",
        ["lead_id"],
        unique=False,
    )
    op.create_foreign_key(
        "fk_cfv_org_lead",
        "custom_field_values",
        "leads",
        ["organization_id", "lead_id"],
        ["organization_id", "id"],
        ondelete="CASCADE",
    )
    op.drop_constraint(
        op.f("ck_custom_field_values_ck_cfv_exactly_one_target"),
        "custom_field_values",
        type_="check",
    )
    op.create_check_constraint(
        "ck_cfv_exactly_one_target",
        "custom_field_values",
        "(entity_type = 'account' AND account_id IS NOT NULL AND contact_id IS NULL AND lead_id IS NULL) OR "
        "(entity_type = 'contact' AND contact_id IS NOT NULL AND account_id IS NULL AND lead_id IS NULL) OR "
        "(entity_type = 'lead' AND lead_id IS NOT NULL AND account_id IS NULL AND contact_id IS NULL)",
    )
    op.create_index(
        "ix_cfv_unique_lead",
        "custom_field_values",
        ["organization_id", "field_definition_id", "lead_id"],
        unique=True,
        sqlite_where=sa.text("lead_id IS NOT NULL"),
        postgresql_where=sa.text("lead_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_cfv_unique_lead", table_name="custom_field_values")
    op.drop_constraint(
        op.f("ck_custom_field_values_ck_cfv_exactly_one_target"),
        "custom_field_values",
        type_="check",
    )
    op.create_check_constraint(
        "ck_cfv_exactly_one_target",
        "custom_field_values",
        "(entity_type = 'account' AND account_id IS NOT NULL AND contact_id IS NULL) OR "
        "(entity_type = 'contact' AND contact_id IS NOT NULL AND account_id IS NULL)",
    )
    op.drop_constraint("fk_cfv_org_lead", "custom_field_values", type_="foreignkey")
    op.drop_index(
        op.f("ix_custom_field_values_lead_id"), table_name="custom_field_values"
    )
    op.drop_column("custom_field_values", "lead_id")

    op.drop_index(op.f("ix_leads_owner_membership_id"), table_name="leads")
    op.drop_index(op.f("ix_leads_organization_id"), table_name="leads")
    op.drop_index(op.f("ix_leads_assigned_team_id"), table_name="leads")
    op.drop_index("ix_leads_org_team", table_name="leads")
    op.drop_index("ix_leads_org_status_created", table_name="leads")
    op.drop_index("ix_leads_org_owner", table_name="leads")
    op.drop_index("ix_leads_org_lead_status", table_name="leads")
    op.drop_table("leads")