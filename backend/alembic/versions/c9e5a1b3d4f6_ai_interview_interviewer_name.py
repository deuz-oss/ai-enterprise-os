"""AI Interview: nama persona pewawancara AI per tenant

Kolom `interviewer_name` di `ai_interview_settings` (NULL = nama bawaan).
Hanya kolom nullable, tanpa backfill.

Revision ID: c9e5a1b3d4f6
Revises: b8d4f0a2c3e5
Create Date: 2026-11-29 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c9e5a1b3d4f6"
down_revision: str | None = "b8d4f0a2c3e5"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("ai_interview_settings") as batch:
        batch.add_column(sa.Column("interviewer_name", sa.String(length=40), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("ai_interview_settings") as batch:
        batch.drop_column("interviewer_name")
