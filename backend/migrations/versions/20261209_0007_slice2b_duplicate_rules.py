"""Slice 2B: tenant duplicate rules table and normalized CRM match columns.

Revision ID: 20261209_0007
Revises: 20261209_0006
Create Date: 2026-12-09 23:40:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261209_0007"
down_revision: Union[str, Sequence[str], None] = "20261209_0006"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "crm_duplicate_rules",
        sa.Column("id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("organization_id", sa.Uuid(as_uuid=False), nullable=False),
        sa.Column("entity_type", sa.String(length=32), nullable=False),
        sa.Column("match_field", sa.String(length=32), nullable=False),
        sa.Column("is_enabled", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["organization_id"],
            ["organizations.id"],
            name=op.f("fk_crm_duplicate_rules_organization_id_organizations"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_crm_duplicate_rules")),
        sa.UniqueConstraint(
            "organization_id",
            "entity_type",
            "match_field",
            name="uq_crm_dup_rules_org_entity_field",
        ),
    )
    op.create_index(
        op.f("ix_crm_duplicate_rules_organization_id"),
        "crm_duplicate_rules",
        ["organization_id"],
        unique=False,
    )

    op.add_column(
        "accounts",
        sa.Column(
            "normalized_name",
            sa.String(length=200),
            server_default="",
            nullable=False,
        ),
    )
    op.create_index(
        "ix_accounts_org_norm_name",
        "accounts",
        ["organization_id", "normalized_name"],
        unique=False,
    )

    op.add_column(
        "contacts",
        sa.Column("normalized_phone", sa.String(length=32), nullable=True),
    )
    op.create_index(
        "ix_contacts_org_norm_phone",
        "contacts",
        ["organization_id", "normalized_phone"],
        unique=False,
    )

    op.add_column(
        "leads",
        sa.Column("normalized_phone", sa.String(length=32), nullable=True),
    )
    op.create_index(
        "ix_leads_org_norm_phone",
        "leads",
        ["organization_id", "normalized_phone"],
        unique=False,
    )

    if op.get_context().dialect.name == "postgresql":
        op.execute(
            "UPDATE accounts SET normalized_name = trim(regexp_replace(lower(name), '\\s+', ' ', 'g'))"
        )
        op.execute(
            "UPDATE contacts SET normalized_phone = NULLIF(regexp_replace(phone, '[^0-9]', '', 'g'), '') WHERE phone IS NOT NULL"
        )
        op.execute(
            "UPDATE leads SET normalized_phone = NULLIF(regexp_replace(phone, '[^0-9]', '', 'g'), '') WHERE phone IS NOT NULL"
        )


def downgrade() -> None:
    op.drop_index("ix_leads_org_norm_phone", table_name="leads")
    op.drop_column("leads", "normalized_phone")

    op.drop_index("ix_contacts_org_norm_phone", table_name="contacts")
    op.drop_column("contacts", "normalized_phone")

    op.drop_index("ix_accounts_org_norm_name", table_name="accounts")
    op.drop_column("accounts", "normalized_name")

    op.drop_index(
        op.f("ix_crm_duplicate_rules_organization_id"),
        table_name="crm_duplicate_rules",
    )
    op.drop_table("crm_duplicate_rules")