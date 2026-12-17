"""anti_curang_wajah_push

Absensi mobile anti-curang: kolom `attendance_records.anomaly_note` dan
`face_match_score`, tabel `face_enrollments` (bukti persetujuan wajah, UU PDP)
dan `device_tokens` (token push FCM per perangkat).

RLS ditambahkan langsung di migrasi yang sama (pola `4eae323acbfb_client_sites_geofencing.py`).

Revision ID: d4f6a8c0e2b3
Revises: c3e5a7b9d1f2
Create Date: 2026-12-15 18:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "d4f6a8c0e2b3"
down_revision: str | None = "c3e5a7b9d1f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_RLS_TABLES = ("face_enrollments", "device_tokens")


def _is_pg() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def upgrade() -> None:
    with op.batch_alter_table("attendance_records") as batch_op:
        batch_op.add_column(sa.Column("anomaly_note", sa.String(length=300), nullable=True))
        batch_op.add_column(sa.Column("face_match_score", sa.Float(), nullable=True))

    op.create_table(
        "face_enrollments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("employee_id", sa.Uuid(), nullable=False),
        sa.Column("consent_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consent_version", sa.String(length=20), nullable=False),
        sa.Column("reference_selfie_key", sa.String(length=500), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"]),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "employee_id", name="uq_face_enrollment_emp"),
    )
    op.create_index(
        op.f("ix_face_enrollments_tenant_id"), "face_enrollments", ["tenant_id"], unique=False
    )
    op.create_index(
        op.f("ix_face_enrollments_employee_id"), "face_enrollments", ["employee_id"], unique=False
    )

    op.create_table(
        "device_tokens",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("token", sa.String(length=512), nullable=False),
        sa.Column("platform", sa.String(length=20), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["tenant_id"], ["tenants.id"]),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "token", name="uq_device_token_tenant_token"),
    )
    op.create_index(
        op.f("ix_device_tokens_tenant_id"), "device_tokens", ["tenant_id"], unique=False
    )
    op.create_index(op.f("ix_device_tokens_user_id"), "device_tokens", ["user_id"], unique=False)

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
    op.drop_index(op.f("ix_device_tokens_user_id"), table_name="device_tokens")
    op.drop_index(op.f("ix_device_tokens_tenant_id"), table_name="device_tokens")
    op.drop_table("device_tokens")
    op.drop_index(op.f("ix_face_enrollments_employee_id"), table_name="face_enrollments")
    op.drop_index(op.f("ix_face_enrollments_tenant_id"), table_name="face_enrollments")
    op.drop_table("face_enrollments")
    with op.batch_alter_table("attendance_records") as batch_op:
        batch_op.drop_column("face_match_score")
        batch_op.drop_column("anomaly_note")
