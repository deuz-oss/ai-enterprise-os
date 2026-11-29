"""Blacklist: hash identitas kandidat yang dilupakan (UU PDP)

Kolom `nik_hash`/`email_hash`/`phone_hash` di `blacklist_entries` -- diisi
saat kandidat ber-entri aktif di-"lupakan" (talentpool.forget_candidate),
supaya profil bisa dibersihkan dari NIK/email/telepon tanpa mematikan
pencocokan blacklist. Hanya kolom nullable, tanpa backfill.

Revision ID: a7c3e9f1b2d4
Revises: 4b32d019ebc2
Create Date: 2026-11-29 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a7c3e9f1b2d4"
down_revision: str | None = "4b32d019ebc2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_COLUMNS = ("nik_hash", "email_hash", "phone_hash")


def upgrade() -> None:
    with op.batch_alter_table("blacklist_entries") as batch:
        for name in _COLUMNS:
            batch.add_column(sa.Column(name, sa.String(length=64), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("blacklist_entries") as batch:
        for name in reversed(_COLUMNS):
            batch.drop_column(name)
