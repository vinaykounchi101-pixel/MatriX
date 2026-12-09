"""CRM Foundation Slice 1: teams, accounts, contacts, account_contacts, and custom fields.

Revision ID: 20261209_0003
Revises: 20261209_0002
Create Date: 2026-12-09 17:15:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261209_0003"
down_revision: Union[str, Sequence[str], None] = "20261209_0002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "teams",
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "status", sa.String(length=32), server_default="active", nullable=False
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_teams_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_teams")),
        sa.UniqueConstraint("organization_id", "id", name="uq_teams_org_id"),
        sa.UniqueConstraint("organization_id", "name", name="uq_teams_org_name"),
    )
    op.create_index(
        op.f("ix_teams_organization_id"), "teams", ["organization_id"], unique=False
    )

    op.create_table(
        "team_memberships",
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("team_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("membership_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column(
            "status", sa.String(length=32), server_default="active", nullable=False
        ),
        sa.Column("joined_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("removed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id", "membership_id"],
            ["organization_memberships.organization_id", "organization_memberships.id"],
            name="fk_team_memberships_org_membership",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "team_id"],
            ["teams.organization_id", "teams.id"],
            name="fk_team_memberships_org_team",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_team_memberships")),
    )
    op.create_index(
        "ix_team_memberships_active_unique",
        "team_memberships",
        ["organization_id", "team_id", "membership_id"],
        unique=True,
        sqlite_where=sa.text("status = 'active'"),
        postgresql_where=sa.text("status = 'active'"),
    )
    op.create_index(
        op.f("ix_team_memberships_membership_id"),
        "team_memberships",
        ["membership_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_team_memberships_organization_id"),
        "team_memberships",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_team_memberships_team_id"),
        "team_memberships",
        ["team_id"],
        unique=False,
    )

    op.create_table(
        "accounts",
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("name", sa.String(length=200), nullable=False),
        sa.Column(
            "account_type",
            sa.String(length=64),
            server_default="customer",
            nullable=False,
        ),
        sa.Column(
            "entity_type",
            sa.String(length=32),
            server_default="organization",
            nullable=False,
        ),
        sa.Column("industry", sa.String(length=100), nullable=True),
        sa.Column("website", sa.String(length=500), nullable=True),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("phone", sa.String(length=40), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("billing_address", sa.JSON(), nullable=True),
        sa.Column("shipping_address", sa.JSON(), nullable=True),
        sa.Column("owner_membership_id", sa.Uuid(as_uuid=False), nullable=True),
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
            name=op.f("fk_accounts_created_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_accounts_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "owner_membership_id"],
            ["organization_memberships.organization_id", "organization_memberships.id"],
            name="fk_accounts_org_owner_membership",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_accounts")),
        sa.UniqueConstraint("organization_id", "id", name="uq_accounts_org_id"),
    )
    op.create_index(
        op.f("ix_accounts_organization_id"),
        "accounts",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_accounts_owner_membership_id"),
        "accounts",
        ["owner_membership_id"],
        unique=False,
    )
    op.create_index(
        "ix_accounts_org_status_name",
        "accounts",
        ["organization_id", "status", "name"],
        unique=False,
    )

    op.create_table(
        "contacts",
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("first_name", sa.String(length=120), nullable=False),
        sa.Column("last_name", sa.String(length=120), nullable=True),
        sa.Column("display_name", sa.String(length=250), nullable=False),
        sa.Column("email", sa.String(length=320), nullable=True),
        sa.Column("phone", sa.String(length=40), nullable=True),
        sa.Column("alternate_phone", sa.String(length=40), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("owner_membership_id", sa.Uuid(as_uuid=False), nullable=True),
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
            name=op.f("fk_contacts_created_by_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_contacts_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "owner_membership_id"],
            ["organization_memberships.organization_id", "organization_memberships.id"],
            name="fk_contacts_org_owner_membership",
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_contacts")),
        sa.UniqueConstraint("organization_id", "id", name="uq_contacts_org_id"),
    )
    op.create_index(
        "ix_contacts_org_active_email",
        "contacts",
        ["organization_id", "email"],
        unique=True,
        sqlite_where=sa.text("email IS NOT NULL AND status = 'active'"),
        postgresql_where=sa.text("email IS NOT NULL AND status = 'active'"),
    )
    op.create_index(
        "ix_contacts_org_phone", "contacts", ["organization_id", "phone"], unique=False
    )
    op.create_index(
        op.f("ix_contacts_organization_id"),
        "contacts",
        ["organization_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_contacts_owner_membership_id"),
        "contacts",
        ["owner_membership_id"],
        unique=False,
    )

    op.create_table(
        "account_contacts",
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("account_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("contact_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("job_title", sa.String(length=150), nullable=True),
        sa.Column("department", sa.String(length=120), nullable=True),
        sa.Column(
            "relationship_type",
            sa.String(length=64),
            server_default="employee",
            nullable=False,
        ),
        sa.Column(
            "is_primary", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column(
            "status", sa.String(length=32), server_default="active", nullable=False
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id", "account_id"],
            ["accounts.organization_id", "accounts.id"],
            name="fk_account_contacts_org_account",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "contact_id"],
            ["contacts.organization_id", "contacts.id"],
            name="fk_account_contacts_org_contact",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_account_contacts")),
    )
    op.create_index(
        "ix_account_contacts_active_pair",
        "account_contacts",
        ["organization_id", "account_id", "contact_id"],
        unique=True,
        sqlite_where=sa.text("status = 'active'"),
        postgresql_where=sa.text("status = 'active'"),
    )
    op.create_index(
        "ix_account_contacts_active_primary",
        "account_contacts",
        ["organization_id", "account_id"],
        unique=True,
        sqlite_where=sa.text("status = 'active' AND is_primary = 1"),
        postgresql_where=sa.text("status = 'active' AND is_primary IS TRUE"),
    )
    op.create_index(
        op.f("ix_account_contacts_account_id"),
        "account_contacts",
        ["account_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_account_contacts_contact_id"),
        "account_contacts",
        ["contact_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_account_contacts_organization_id"),
        "account_contacts",
        ["organization_id"],
        unique=False,
    )

    op.create_table(
        "custom_field_definitions",
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("entity_type", sa.String(length=32), nullable=False),
        sa.Column("field_key", sa.String(length=64), nullable=False),
        sa.Column("label", sa.String(length=120), nullable=False),
        sa.Column("field_type", sa.String(length=32), nullable=False),
        sa.Column(
            "is_required", sa.Boolean(), server_default=sa.text("false"), nullable=False
        ),
        sa.Column("options_json", sa.JSON(), nullable=True),
        sa.Column(
            "status", sa.String(length=32), server_default="active", nullable=False
        ),
        sa.Column("archived_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_custom_field_definitions_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_custom_field_definitions")),
        sa.UniqueConstraint("organization_id", "id", name="uq_custom_field_defs_org_id"),
        sa.UniqueConstraint(
            "organization_id",
            "entity_type",
            "id",
            name="uq_custom_field_defs_org_entity_id",
        ),
        sa.UniqueConstraint(
            "organization_id",
            "entity_type",
            "field_key",
            name="uq_custom_field_defs_org_entity_key",
        ),
    )
    op.create_index(
        op.f("ix_custom_field_definitions_entity_type"),
        "custom_field_definitions",
        ["entity_type"],
        unique=False,
    )
    op.create_index(
        op.f("ix_custom_field_definitions_organization_id"),
        "custom_field_definitions",
        ["organization_id"],
        unique=False,
    )

    op.create_table(
        "custom_field_values",
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("field_definition_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("entity_type", sa.String(length=32), nullable=False),
        sa.Column("account_id", sa.Uuid(as_uuid=False), nullable=True),
        sa.Column("contact_id", sa.Uuid(as_uuid=False), nullable=True),
        sa.Column("value_text", sa.Text(), nullable=True),
        sa.Column("value_integer", sa.BigInteger(), nullable=True),
        sa.Column("value_decimal", sa.Numeric(precision=18, scale=4), nullable=True),
        sa.Column("currency_code", sa.String(length=3), nullable=True),
        sa.Column("value_boolean", sa.Boolean(), nullable=True),
        sa.Column("value_date", sa.Date(), nullable=True),
        sa.Column("value_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "(entity_type = 'account' AND account_id IS NOT NULL AND contact_id IS NULL) OR "
            "(entity_type = 'contact' AND contact_id IS NOT NULL AND account_id IS NULL)",
            name=op.f("ck_custom_field_values_ck_cfv_exactly_one_target"),
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "account_id"],
            ["accounts.organization_id", "accounts.id"],
            name="fk_cfv_org_account",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "contact_id"],
            ["contacts.organization_id", "contacts.id"],
            name="fk_cfv_org_contact",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["organization_id", "entity_type", "field_definition_id"],
            [
                "custom_field_definitions.organization_id",
                "custom_field_definitions.entity_type",
                "custom_field_definitions.id",
            ],
            name="fk_cfv_org_entity_def",
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_custom_field_values")),
    )
    op.create_index(
        "ix_cfv_unique_account",
        "custom_field_values",
        ["organization_id", "field_definition_id", "account_id"],
        unique=True,
        sqlite_where=sa.text("account_id IS NOT NULL"),
        postgresql_where=sa.text("account_id IS NOT NULL"),
    )
    op.create_index(
        "ix_cfv_unique_contact",
        "custom_field_values",
        ["organization_id", "field_definition_id", "contact_id"],
        unique=True,
        sqlite_where=sa.text("contact_id IS NOT NULL"),
        postgresql_where=sa.text("contact_id IS NOT NULL"),
    )
    op.create_index(
        op.f("ix_custom_field_values_account_id"),
        "custom_field_values",
        ["account_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_custom_field_values_contact_id"),
        "custom_field_values",
        ["contact_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_custom_field_values_field_definition_id"),
        "custom_field_values",
        ["field_definition_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_custom_field_values_organization_id"),
        "custom_field_values",
        ["organization_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_custom_field_values_organization_id"),
        table_name="custom_field_values",
    )
    op.drop_index(
        op.f("ix_custom_field_values_field_definition_id"),
        table_name="custom_field_values",
    )
    op.drop_index(
        op.f("ix_custom_field_values_contact_id"), table_name="custom_field_values"
    )
    op.drop_index(
        op.f("ix_custom_field_values_account_id"), table_name="custom_field_values"
    )
    op.drop_index("ix_cfv_unique_contact", table_name="custom_field_values")
    op.drop_index("ix_cfv_unique_account", table_name="custom_field_values")
    op.drop_table("custom_field_values")

    op.drop_index(
        op.f("ix_custom_field_definitions_organization_id"),
        table_name="custom_field_definitions",
    )
    op.drop_index(
        op.f("ix_custom_field_definitions_entity_type"),
        table_name="custom_field_definitions",
    )
    op.drop_table("custom_field_definitions")

    op.drop_index(
        op.f("ix_account_contacts_organization_id"), table_name="account_contacts"
    )
    op.drop_index(
        op.f("ix_account_contacts_contact_id"), table_name="account_contacts"
    )
    op.drop_index(
        op.f("ix_account_contacts_account_id"), table_name="account_contacts"
    )
    op.drop_index("ix_account_contacts_active_primary", table_name="account_contacts")
    op.drop_index("ix_account_contacts_active_pair", table_name="account_contacts")
    op.drop_table("account_contacts")

    op.drop_index(op.f("ix_contacts_owner_membership_id"), table_name="contacts")
    op.drop_index(op.f("ix_contacts_organization_id"), table_name="contacts")
    op.drop_index("ix_contacts_org_phone", table_name="contacts")
    op.drop_index("ix_contacts_org_active_email", table_name="contacts")
    op.drop_table("contacts")

    op.drop_index("ix_accounts_org_status_name", table_name="accounts")
    op.drop_index(op.f("ix_accounts_owner_membership_id"), table_name="accounts")
    op.drop_index(op.f("ix_accounts_organization_id"), table_name="accounts")
    op.drop_table("accounts")

    op.drop_index(op.f("ix_team_memberships_team_id"), table_name="team_memberships")
    op.drop_index(
        op.f("ix_team_memberships_organization_id"), table_name="team_memberships"
    )
    op.drop_index(
        op.f("ix_team_memberships_membership_id"), table_name="team_memberships"
    )
    op.drop_index("ix_team_memberships_active_unique", table_name="team_memberships")
    op.drop_table("team_memberships")

    op.drop_index(op.f("ix_teams_organization_id"), table_name="teams")
    op.drop_table("teams")
