"""Slice 1A: enforce case-insensitive unique team names per organization at DB layer.

Revision ID: 20261209_0004
Revises: 20261209_0003
Create Date: 2026-12-09 22:30:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "20261209_0004"
down_revision: Union[str, Sequence[str], None] = "20261209_0003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index(
        "uq_teams_org_lower_name",
        "teams",
        ["organization_id", sa.text("lower(name)")],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_teams_org_lower_name", table_name="teams")
