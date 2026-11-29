"""AI Interview: info posisi untuk sesi tanya-jawab kandidat

Kolom `candidate_info` di `ai_interview_templates`: info yang boleh
disampaikan pewawancara AI saat kandidat bertanya di akhir interview.
Hanya kolom nullable, tanpa backfill.

Revision ID: d0f6b2c4e5a7
Revises: c9e5a1b3d4f6
Create Date: 2026-11-29 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d0f6b2c4e5a7"
down_revision: str | None = "c9e5a1b3d4f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("ai_interview_templates") as batch:
        batch.add_column(sa.Column("candidate_info", sa.Text(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("ai_interview_templates") as batch:
        batch.drop_column("candidate_info")
