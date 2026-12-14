"""Tenant lama tanpa langganan tetap internal saat billing produksi menyala.

Mulai revisi ini produksi berjalan APP_MODE=commercial secara bawaan.
Tenant `billing_mode=inherit` yang belum punya langganan aktif/menunggak
selama ini bebas biaya karena APP_MODE global masih internal; tanpa langkah
ini mereka langsung terkunci ("Tenant belum berlangganan") begitu deploy.
Mereka diberi `billing_mode=internal` eksplisit sehingga perilakunya sama
seperti sebelum deploy; tenant baru tetap `inherit` dan ikut commercial.
Platform admin bisa memindahkan tenant ke commercial kapan saja lewat
`PATCH /platform/tenants/{id}/billing-mode`.

Downgrade tidak mengubah data (tidak bisa membedakan tenant yang diubah
migrasi ini dari yang di-set manual).

Revision ID: b2d4f6a8c0e1
Revises: a9c3e5f7b1d2
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "b2d4f6a8c0e1"
down_revision: str | None = "a9c3e5f7b1d2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Enum non-native menyimpan nama member; nilai lama ikut dicek untuk berjaga.
_STATUS_BERLAKU = ("active", "past_due", "aktif", "menunggak")


def upgrade() -> None:
    bind = op.get_bind()
    is_pg = bind.dialect.name == "postgresql"
    tenant_ids = [
        row[0]
        for row in bind.execute(
            sa.text("SELECT id FROM tenants WHERE billing_mode IS NULL OR billing_mode = 'inherit'")
        )
    ]
    for tenant_id in tenant_ids:
        if is_pg:
            # tenant_subscriptions memakai FORCE ROW LEVEL SECURITY.
            bind.execute(
                sa.text("SELECT set_config('app.current_tenant', :tid, true)"),
                {"tid": str(tenant_id)},
            )
        berlangganan = bind.execute(
            sa.text(
                "SELECT 1 FROM tenant_subscriptions "
                "WHERE tenant_id = :tid AND status IN :statuses LIMIT 1"
            ).bindparams(sa.bindparam("statuses", expanding=True)),
            {"tid": tenant_id, "statuses": list(_STATUS_BERLAKU)},
        ).first()
        if berlangganan is None:
            bind.execute(
                sa.text("UPDATE tenants SET billing_mode = 'internal' WHERE id = :tid"),
                {"tid": tenant_id},
            )
    if is_pg:
        bind.execute(sa.text("SELECT set_config('app.current_tenant', '', true)"))


def downgrade() -> None:
    pass
