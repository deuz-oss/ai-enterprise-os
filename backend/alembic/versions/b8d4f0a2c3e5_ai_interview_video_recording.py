"""AI Interview: rekaman video kandidat (ruang interview bergaya video call)

Kolom rekaman video kamera kandidat di `ai_interview_responses`: object key
file gabungan, daftar potongan yang diunggah selama panggilan, ukuran, dan
MIME. Hanya kolom nullable, tanpa backfill.

Revision ID: b8d4f0a2c3e5
Revises: a7c3e9f1b2d4
Create Date: 2026-11-29 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b8d4f0a2c3e5"
down_revision: str | None = "a7c3e9f1b2d4"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("ai_interview_responses") as batch:
        batch.add_column(sa.Column("video_object_key", sa.String(length=500), nullable=True))
        batch.add_column(sa.Column("video_parts_json", sa.Text(), nullable=True))
        batch.add_column(sa.Column("video_size_bytes", sa.Integer(), nullable=True))
        batch.add_column(sa.Column("video_mime", sa.String(length=40), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("ai_interview_responses") as batch:
        batch.drop_column("video_mime")
        batch.drop_column("video_size_bytes")
        batch.drop_column("video_parts_json")
        batch.drop_column("video_object_key")
