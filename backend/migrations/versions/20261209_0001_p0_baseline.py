"""P0 empty baseline revision for Alembic verification.

No CRM or business tables are created in P0.

Revision ID: 20261209_0001
Revises:
Create Date: 2026-12-09 14:55:00
"""

from typing import Sequence, Union

revision: str = "20261209_0001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Baseline no-op revision verifying Alembic migration chain."""


def downgrade() -> None:
    """Baseline no-op downgrade."""

