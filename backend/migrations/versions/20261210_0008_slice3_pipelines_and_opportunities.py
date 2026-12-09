"""Slice 3: configurable pipelines, stages, opportunities, and opportunity custom-field target.

Revision ID: 20261210_0008
Revises: 20261209_0007
Create Date: 2026-12-10 00:15:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261210_0008"
down_revision: Union[str, Sequence[str], None] = "20261209_0007"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "pipelines",
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "is_default",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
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
            name=op.f("fk_pipelines_created_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_pipelines_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pipelines")),
        sa.UniqueConstraint("organization_id", "id", name="uq_pipelines_org_id"),
    )
    op.create_index(
        op.f("ix_pipelines_organization_id"),
        "pipelines",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        "ix_pipelines_org_active_name_lower",
        "pipelines",
        ["organization_id", sa.text("lower(name)")],
        unique=True,
        sqlite_where=sa.text("status = 'active'"),
        postgresql_where=sa.text("status = 'active'"),
    )
    op.create_index(
        "ix_pipelines_org_active_default",
        "pipelines",
        ["organization_id"],
        unique=True,
        sqlite_where=sa.text("is_default = 1 AND status = 'active'"),
        postgresql_where=sa.text("is_default IS TRUE AND status = 'active'"),
    )

    op.create_table(
        "pipeline_stages",
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("pipeline_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column(
            "stage_category",
            sa.String(length=32),
            server_default="open",
            nullable=False,
        ),
        sa.Column("display_order", sa.Integer(), nullable=False),
        sa.Column("required_fields_json", sa.JSON(), nullable=False),
        sa.Column(
            "requires_lost_reason",
            sa.Boolean(),
            server_default=sa.text("false"),
            nullable=False,
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            server_default=sa.text("true"),
            nullable=False,
        ),
        sa.Column("deactivated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id", "pipeline_id"],
            ["pipelines.organization_id", "pipelines.id"],
            name="fk_pipeline_stages_org_pipeline",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_pipeline_stages")),
        sa.UniqueConstraint("organization_id", "id", name="uq_pipeline_stages_org_id"),
        sa.UniqueConstraint(
            "organization_id",
            "pipeline_id",
            "id",
            name="uq_pipeline_stages_org_pipeline_id",
        ),
    )
    op.create_index(
        op.f("ix_pipeline_stages_organization_id"),
        "pipeline_stages",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_pipeline_stages_pipeline_id"),
        "pipeline_stages",
        ["pipeline_id"],
        unique=False,
    )
    op.create_index(
        "ix_pipeline_stages_pipeline_order",
        "pipeline_stages",
        ["organization_id", "pipeline_id", "display_order"],
        unique=False,
    )
    op.create_index(
        "ix_pipeline_stages_active_name_lower",
        "pipeline_stages",
        ["organization_id", "pipeline_id", sa.text("lower(name)")],
        unique=True,
        sqlite_where=sa.text("is_active = 1"),
        postgresql_where=sa.text("is_active IS TRUE"),
    )

    op.create_table(
        "opportunities",
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("title", sa.String(length=200), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("pipeline_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("stage_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("amount", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("currency_code", sa.String(length=3), nullable=True),
        sa.Column("expected_close_date", sa.Date(), nullable=True),
        sa.Column("lost_reason", sa.Text(), nullable=True),
        sa.Column("closed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("owner_membership_id", sa.Uuid(as_uuid=False), nullable=True),
        sa.Column("assigned_team_id", sa.Uuid(as_uuid=False), nullable=True),
        sa.Column("account_id", sa.Uuid(as_uuid=False), nullable=True),
        sa.Column("contact_id", sa.Uuid(as_uuid=False), nullable=True),
        sa.Column("lead_id", sa.Uuid(as_uuid=False), nullable=True),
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
            name=op.f("fk_opportunities_created_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_opportunities_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "pipeline_id"],
            ["pipelines.organization_id", "pipelines.id"],
            name="fk_opportunities_org_pipeline",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "pipeline_id", "stage_id"],
            [
                "pipeline_stages.organization_id",
                "pipeline_stages.pipeline_id",
                "pipeline_stages.id",
            ],
            name="fk_opportunities_org_pipeline_stage",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "owner_membership_id"],
            ["organization_memberships.organization_id", "organization_memberships.id"],
            name="fk_opportunities_org_owner_membership",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "assigned_team_id"],
            ["teams.organization_id", "teams.id"],
            name="fk_opportunities_org_assigned_team",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "account_id"],
            ["accounts.organization_id", "accounts.id"],
            name="fk_opportunities_org_account",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "contact_id"],
            ["contacts.organization_id", "contacts.id"],
            name="fk_opportunities_org_contact",
            ondelete="NO ACTION",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "lead_id"],
            ["leads.organization_id", "leads.id"],
            name="fk_opportunities_org_lead",
            ondelete="NO ACTION",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_opportunities")),
        sa.UniqueConstraint("organization_id", "id", name="uq_opportunities_org_id"),
    )
    op.create_index(
        op.f("ix_opportunities_organization_id"),
        "opportunities",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_opportunities_pipeline_id"),
        "opportunities",
        ["pipeline_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_opportunities_stage_id"),
        "opportunities",
        ["stage_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_opportunities_owner_membership_id"),
        "opportunities",
        ["owner_membership_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_opportunities_assigned_team_id"),
        "opportunities",
        ["assigned_team_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_opportunities_account_id"),
        "opportunities",
        ["account_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_opportunities_contact_id"),
        "opportunities",
        ["contact_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_opportunities_lead_id"),
        "opportunities",
        ["lead_id"],
        unique=False,
    )
    op.create_index(
        "ix_opportunities_org_status_created",
        "opportunities",
        ["organization_id", "status", "created_at"],
        unique=False,
    )
    op.create_index(
        "ix_opportunities_org_pipeline_stage",
        "opportunities",
        ["organization_id", "pipeline_id", "stage_id"],
        unique=False,
    )
    op.create_index(
        "ix_opportunities_org_owner",
        "opportunities",
        ["organization_id", "owner_membership_id"],
        unique=False,
    )
    op.create_index(
        "ix_opportunities_org_team",
        "opportunities",
        ["organization_id", "assigned_team_id"],
        unique=False,
    )
    op.create_index(
        "ix_opportunities_org_account",
        "opportunities",
        ["organization_id", "account_id"],
        unique=False,
    )
    op.create_index(
        "ix_opportunities_org_contact",
        "opportunities",
        ["organization_id", "contact_id"],
        unique=False,
    )
    op.create_index(
        "ix_opportunities_org_lead",
        "opportunities",
        ["organization_id", "lead_id"],
        unique=False,
    )

    op.add_column(
        "custom_field_values",
        sa.Column("opportunity_id", sa.Uuid(as_uuid=False), nullable=True),
    )
    op.create_index(
        op.f("ix_custom_field_values_opportunity_id"),
        "custom_field_values",
        ["opportunity_id"],
        unique=False,
    )
    op.create_foreign_key(
        "fk_cfv_org_opportunity",
        "custom_field_values",
        "opportunities",
        ["organization_id", "opportunity_id"],
        ["organization_id", "id"],
        ondelete="CASCADE",
    )
    op.drop_constraint(
        op.f("ck_custom_field_values_ck_cfv_exactly_one_target"),
        "custom_field_values",
        type_="check",
    )
    op.create_check_constraint(
        op.f("ck_custom_field_values_ck_cfv_exactly_one_target"),
        "custom_field_values",
        "(entity_type = 'account' AND account_id IS NOT NULL AND contact_id IS NULL AND lead_id IS NULL AND opportunity_id IS NULL) OR "
        "(entity_type = 'contact' AND contact_id IS NOT NULL AND account_id IS NULL AND lead_id IS NULL AND opportunity_id IS NULL) OR "
        "(entity_type = 'lead' AND lead_id IS NOT NULL AND account_id IS NULL AND contact_id IS NULL AND opportunity_id IS NULL) OR "
        "(entity_type = 'opportunity' AND opportunity_id IS NOT NULL AND account_id IS NULL AND contact_id IS NULL AND lead_id IS NULL)",
    )
    op.create_index(
        "ix_cfv_unique_opportunity",
        "custom_field_values",
        ["organization_id", "field_definition_id", "opportunity_id"],
        unique=True,
        sqlite_where=sa.text("opportunity_id IS NOT NULL"),
        postgresql_where=sa.text("opportunity_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_cfv_unique_opportunity", table_name="custom_field_values")
    op.drop_constraint(
        op.f("ck_custom_field_values_ck_cfv_exactly_one_target"),
        "custom_field_values",
        type_="check",
    )
    op.create_check_constraint(
        op.f("ck_custom_field_values_ck_cfv_exactly_one_target"),
        "custom_field_values",
        "(entity_type = 'account' AND account_id IS NOT NULL AND contact_id IS NULL AND lead_id IS NULL) OR "
        "(entity_type = 'contact' AND contact_id IS NOT NULL AND account_id IS NULL AND lead_id IS NULL) OR "
        "(entity_type = 'lead' AND lead_id IS NOT NULL AND account_id IS NULL AND contact_id IS NULL)",
    )
    op.drop_constraint(
        "fk_cfv_org_opportunity", "custom_field_values", type_="foreignkey"
    )
    op.drop_index(
        op.f("ix_custom_field_values_opportunity_id"),
        table_name="custom_field_values",
    )
    op.drop_column("custom_field_values", "opportunity_id")

    op.drop_index("ix_opportunities_org_lead", table_name="opportunities")
    op.drop_index("ix_opportunities_org_contact", table_name="opportunities")
    op.drop_index("ix_opportunities_org_account", table_name="opportunities")
    op.drop_index("ix_opportunities_org_team", table_name="opportunities")
    op.drop_index("ix_opportunities_org_owner", table_name="opportunities")
    op.drop_index("ix_opportunities_org_pipeline_stage", table_name="opportunities")
    op.drop_index("ix_opportunities_org_status_created", table_name="opportunities")
    op.drop_index(op.f("ix_opportunities_lead_id"), table_name="opportunities")
    op.drop_index(op.f("ix_opportunities_contact_id"), table_name="opportunities")
    op.drop_index(op.f("ix_opportunities_account_id"), table_name="opportunities")
    op.drop_index(op.f("ix_opportunities_assigned_team_id"), table_name="opportunities")
    op.drop_index(op.f("ix_opportunities_owner_membership_id"), table_name="opportunities")
    op.drop_index(op.f("ix_opportunities_stage_id"), table_name="opportunities")
    op.drop_index(op.f("ix_opportunities_pipeline_id"), table_name="opportunities")
    op.drop_index(op.f("ix_opportunities_organization_id"), table_name="opportunities")
    op.drop_table("opportunities")

    op.drop_index("ix_pipeline_stages_active_name_lower", table_name="pipeline_stages")
    op.drop_index("ix_pipeline_stages_pipeline_order", table_name="pipeline_stages")
    op.drop_index(op.f("ix_pipeline_stages_pipeline_id"), table_name="pipeline_stages")
    op.drop_index(op.f("ix_pipeline_stages_organization_id"), table_name="pipeline_stages")
    op.drop_table("pipeline_stages")

    op.drop_index("ix_pipelines_org_active_default", table_name="pipelines")
    op.drop_index("ix_pipelines_org_active_name_lower", table_name="pipelines")
    op.drop_index(op.f("ix_pipelines_organization_id"), table_name="pipelines")
    op.drop_table("pipelines")
