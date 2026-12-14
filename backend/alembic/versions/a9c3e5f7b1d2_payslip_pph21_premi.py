"""Premi JKK/JKM/Kesehatan pemberi kerja per slip untuk bruto PPh 21.

PMK 168/2023 memasukkan premi JKK, JKM, dan BPJS Kesehatan yang dibayar
pemberi kerja ke penghasilan bruto PPh 21. Kolom ini menyimpannya per slip
supaya hitung ulang pajak (edit komponen, rekonsiliasi Desember) memakai angka
yang sama dengan saat slip dibuat. Slip lama bernilai 0.

Revision ID: a9c3e5f7b1d2
Revises: f4b8d2a6c1e9
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "a9c3e5f7b1d2"
down_revision: str | None = "f4b8d2a6c1e9"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("payslips") as batch:
        batch.add_column(
            sa.Column(
                "pph21_premi",
                sa.Numeric(14, 2),
                nullable=False,
                server_default="0",
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("payslips") as batch:
        batch.drop_column("pph21_premi")
