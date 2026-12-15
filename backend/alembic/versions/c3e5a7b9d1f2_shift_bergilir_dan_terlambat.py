"""shift_bergilir_dan_terlambat

Tabel `shifts` (definisi shift + toleransi terlambat) dan `shift_assignments`
(jadwal shift per karyawan per tanggal, untuk shift bergilir), plus kolom
`attendance_records.late_minutes` yang diisi otomatis saat clock-in.

RLS ditambahkan langsung di migrasi yang sama (pola `4eae323acbfb_client_sites_geofencing.py`).

Revision ID: c3e5a7b9d1f2
Revises: b2d4f6a8c0e1
Create Date: 2026-12-15 17:10:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "c3e5a7b9d1f2"
down_revision: str | None = "b2d4f6a8c0e1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_RLS_TABLES = ("shifts", "shift_assignments")


def _is_pg() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def upgrade() -> None:
    op.create_table(
        "shifts",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=100), nullable=False),
        sa.Column("start_time", sa.Time(), nullable=False),
        sa.Column("end_time", sa.Time(), nullable=False),
        sa.Column("grace_minutes", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_shifts_tenant_id"), "shifts", ["tenant_id"], unique=False)

    op.create_table(
        "shift_assignments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("employee_id", sa.Uuid(), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("shift_id", sa.Uuid(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"]),
        sa.ForeignKeyConstraint(["shift_id"], ["shifts.id"]),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("employee_id", "date", name="uq_shift_assignment_day"),
    )
    op.create_index(
        op.f("ix_shift_assignments_tenant_id"), "shift_assignments", ["tenant_id"], unique=False
    )
    op.create_index(
        op.f("ix_shift_assignments_employee_id"),
        "shift_assignments",
        ["employee_id"],
        unique=False,
    )
    op.create_index(op.f("ix_shift_assignments_date"), "shift_assignments", ["date"], unique=False)

    with op.batch_alter_table("attendance_records") as batch_op:
        batch_op.add_column(
            sa.Column("late_minutes", sa.Integer(), server_default="0", nullable=False)
        )

    if not _is_pg():
        return
    for table in _RLS_TABLES:
        op.execute(sa.text(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY"))
        op.execute(sa.text(f"ALTER TABLE {table} FORCE ROW LEVEL SECURITY"))
        op.execute(
            sa.text(
                f"""
                CREATE POLICY tenant_isolation ON {table}
                USING (tenant_id::text = current_setting('app.current_tenant', true))
                WITH CHECK (tenant_id::text = current_setting('app.current_tenant', true));
                """
            )
        )


def downgrade() -> None:
    if _is_pg():
        for table in _RLS_TABLES:
            op.execute(sa.text(f"DROP POLICY IF EXISTS tenant_isolation ON {table}"))
            op.execute(sa.text(f"ALTER TABLE {table} NO FORCE ROW LEVEL SECURITY"))
            op.execute(sa.text(f"ALTER TABLE {table} DISABLE ROW LEVEL SECURITY"))
    with op.batch_alter_table("attendance_records") as batch_op:
        batch_op.drop_column("late_minutes")
    op.drop_index(op.f("ix_shift_assignments_date"), table_name="shift_assignments")
    op.drop_index(op.f("ix_shift_assignments_employee_id"), table_name="shift_assignments")
    op.drop_index(op.f("ix_shift_assignments_tenant_id"), table_name="shift_assignments")
    op.drop_table("shift_assignments")
    op.drop_index(op.f("ix_shifts_tenant_id"), table_name="shifts")
    op.drop_table("shifts")
