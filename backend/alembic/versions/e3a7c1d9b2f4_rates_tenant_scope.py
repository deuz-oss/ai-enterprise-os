"""Tarif: kolom tenant_id (override per tenant) + unik per tenant

Dulu `pph21_configs`, `bpjs_configs`, `billing_tax_configs`, dan
`bank_fee_configs` global penuh: admin tenant mana pun yang menulis tarif
baru ikut mengubah PPh21/BPJS/admin bank yang dipakai payroll semua tenant.
Kini `tenant_id` NULL = tarif global (seed), terisi = override milik tenant.
Baris lama tetap global (NULL) -- tidak ada cara aman menebak pemiliknya.

Revision ID: e3a7c1d9b2f4
Revises: d0f6b2c4e5a7
Create Date: 2026-12-14 00:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e3a7c1d9b2f4"
down_revision: str | None = "d0f6b2c4e5a7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_VERSIONED = (
    ("pph21_configs", "uq_pph21_effective", "uq_pph21_tenant_effective"),
    ("bpjs_configs", "uq_bpjs_effective", "uq_bpjs_tenant_effective"),
    ("billing_tax_configs", "uq_billing_effective", "uq_billing_tenant_effective"),
)
# Hanya berlaku untuk constraint unik yang tidak bernama (SQLite).
_UQ_NAMING = {"uq": "uq_%(table_name)s_%(column_0_name)s"}


def _add_tenant_column(batch, table: str) -> None:
    batch.add_column(sa.Column("tenant_id", sa.Uuid(), nullable=True))
    batch.create_index(op.f(f"ix_{table}_tenant_id"), ["tenant_id"], unique=False)
    batch.create_foreign_key(f"fk_{table}_tenant_id_tenants", "tenants", ["tenant_id"], ["id"])


def _bank_name_uniques() -> list[str]:
    """Nama constraint unik lama pada `bank_fee_configs.bank_name`.

    Database hasil `create_all` model lama (`unique=True`) tidak memakai nama
    `uq_bank_fee_name`: di PostgreSQL bernama `bank_fee_configs_bank_name_key`,
    di SQLite tanpa nama (diberi nama oleh `_UQ_NAMING` saat batch).
    """
    uniques = sa.inspect(op.get_bind()).get_unique_constraints("bank_fee_configs")
    return [
        uq["name"] or "uq_bank_fee_configs_bank_name"
        for uq in uniques
        if uq["column_names"] == ["bank_name"]
    ]


def upgrade() -> None:
    for table, old_uq, new_uq in _VERSIONED:
        with op.batch_alter_table(table) as batch:
            _add_tenant_column(batch, table)
            batch.drop_constraint(old_uq, type_="unique")
            batch.create_unique_constraint(new_uq, ["tenant_id", "effective_from"])
    old_uniques = _bank_name_uniques()
    with op.batch_alter_table("bank_fee_configs", naming_convention=_UQ_NAMING) as batch:
        _add_tenant_column(batch, "bank_fee_configs")
        for name in old_uniques:
            batch.drop_constraint(name, type_="unique")
        batch.create_unique_constraint("uq_bank_fee_tenant_name", ["tenant_id", "bank_name"])


def downgrade() -> None:
    # Override tenant dibuang: skema lama tidak bisa menampungnya tanpa
    # melanggar unik global.
    for table in ("pph21_configs", "bpjs_configs", "billing_tax_configs", "bank_fee_configs"):
        op.execute(sa.text(f"DELETE FROM {table} WHERE tenant_id IS NOT NULL"))
    with op.batch_alter_table("bank_fee_configs") as batch:
        batch.drop_constraint("uq_bank_fee_tenant_name", type_="unique")
        batch.create_unique_constraint("uq_bank_fee_name", ["bank_name"])
        batch.drop_constraint("fk_bank_fee_configs_tenant_id_tenants", type_="foreignkey")
        batch.drop_index(op.f("ix_bank_fee_configs_tenant_id"))
        batch.drop_column("tenant_id")
    for table, old_uq, new_uq in _VERSIONED:
        with op.batch_alter_table(table) as batch:
            batch.drop_constraint(new_uq, type_="unique")
            batch.create_unique_constraint(old_uq, ["effective_from"])
            batch.drop_constraint(f"fk_{table}_tenant_id_tenants", type_="foreignkey")
            batch.drop_index(op.f(f"ix_{table}_tenant_id"))
            batch.drop_column("tenant_id")
