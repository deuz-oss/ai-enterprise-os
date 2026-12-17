"""Modul KPI & Sasaran (KPI 2027 SPC).

Sembilan tabel: pengaturan KPI per tenant, departemen, periode tahunan,
sasaran departemen, butir KPI, check-in bulanan, log aktivitas, review
kuartal, dan tindak lanjut review. RLS Postgres ditambahkan langsung di
migrasi yang sama (pola `69685a8996cc_saved_lead_views_table.py`).

Catatan urutan: migrasi ini berdiri di atas head main `b2d4f6a8c0e1`. Bila
PR lain yang menambah migrasi (mis. absensi shift / wajah) di-merge lebih
dulu, `down_revision` di sini perlu dipindah ke head terbaru supaya tidak
ada dua head.

Revision ID: f1a3c5e7b9d2
Revises: b2d4f6a8c0e1
Create Date: 2026-12-17 00:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f1a3c5e7b9d2"
down_revision: str | None = "b2d4f6a8c0e1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = (
    "kpi_settings",
    "kpi_departments",
    "kpi_periods",
    "kpi_objectives",
    "kpi_items",
    "kpi_checkins",
    "kpi_activities",
    "kpi_reviews",
    "kpi_review_actions",
)


def _is_pg() -> bool:
    return op.get_bind().dialect.name == "postgresql"


def upgrade() -> None:
    op.create_table(
        "kpi_periods",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("year", sa.Integer(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("company_goal", sa.Text(), nullable=True),
        sa.Column("submission_deadline", sa.Date(), nullable=True),
        sa.Column("is_closed", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "year", name="uq_kpi_periods_year"),
    )
    op.create_index(op.f("ix_kpi_periods_tenant_id"), "kpi_periods", ["tenant_id"], unique=False)
    op.create_table(
        "kpi_departments",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("head_user_id", sa.Uuid(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["head_user_id"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_kpi_departments_tenant_id"), "kpi_departments", ["tenant_id"], unique=False
    )
    op.create_table(
        "kpi_settings",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("coordinator_user_id", sa.Uuid(), nullable=True),
        sa.Column("director_user_ids", sa.Text(), nullable=False),
        sa.Column("checkin_deadline_day", sa.Integer(), nullable=False),
        sa.Column("kpi_green_min", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("kpi_yellow_min", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("dept_green_min", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("dept_yellow_min", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("max_achievement_pct", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("min_kpis", sa.Integer(), nullable=False),
        sa.Column("max_kpis", sa.Integer(), nullable=False),
        sa.Column(
            "visibility",
            sa.Enum("all", "own", name="kpivisibility", native_enum=False, length=10),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["coordinator_user_id"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", name="uq_kpi_settings_tenant"),
    )
    op.create_index(op.f("ix_kpi_settings_tenant_id"), "kpi_settings", ["tenant_id"], unique=False)
    op.create_table(
        "kpi_objectives",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("period_id", sa.Uuid(), nullable=False),
        sa.Column("department_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column(
            "status",
            sa.Enum(
                "draft",
                "submitted",
                "reviewed",
                "locked",
                "returned",
                name="objectivestatus",
                native_enum=False,
                length=20,
            ),
            nullable=False,
        ),
        sa.Column("return_note", sa.Text(), nullable=True),
        sa.Column("submitted_by", sa.Uuid(), nullable=True),
        sa.Column("submitted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reviewed_by", sa.Uuid(), nullable=True),
        sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("locked_by", sa.Uuid(), nullable=True),
        sa.Column("locked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["department_id"],
            ["kpi_departments.id"],
        ),
        sa.ForeignKeyConstraint(
            ["locked_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["period_id"],
            ["kpi_periods.id"],
        ),
        sa.ForeignKeyConstraint(
            ["reviewed_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["submitted_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "tenant_id", "period_id", "department_id", name="uq_kpi_objective_dept"
        ),
    )
    op.create_index(
        op.f("ix_kpi_objectives_department_id"), "kpi_objectives", ["department_id"], unique=False
    )
    op.create_index(
        op.f("ix_kpi_objectives_period_id"), "kpi_objectives", ["period_id"], unique=False
    )
    op.create_index(
        op.f("ix_kpi_objectives_tenant_id"), "kpi_objectives", ["tenant_id"], unique=False
    )
    op.create_table(
        "kpi_reviews",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("period_id", sa.Uuid(), nullable=False),
        sa.Column("department_id", sa.Uuid(), nullable=False),
        sa.Column("quarter", sa.Integer(), nullable=False),
        sa.Column("went_well", sa.Text(), nullable=True),
        sa.Column("obstacles", sa.Text(), nullable=True),
        sa.Column("decisions", sa.Text(), nullable=True),
        sa.Column(
            "status",
            sa.Enum("draft", "approved", name="reviewstatus", native_enum=False, length=10),
            nullable=False,
        ),
        sa.Column("approved_score", sa.Numeric(precision=6, scale=2), nullable=True),
        sa.Column("approved_by", sa.Uuid(), nullable=True),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["approved_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["department_id"],
            ["kpi_departments.id"],
        ),
        sa.ForeignKeyConstraint(
            ["period_id"],
            ["kpi_periods.id"],
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "tenant_id", "period_id", "department_id", "quarter", name="uq_kpi_review_quarter"
        ),
    )
    op.create_index(
        op.f("ix_kpi_reviews_department_id"), "kpi_reviews", ["department_id"], unique=False
    )
    op.create_index(op.f("ix_kpi_reviews_period_id"), "kpi_reviews", ["period_id"], unique=False)
    op.create_index(op.f("ix_kpi_reviews_tenant_id"), "kpi_reviews", ["tenant_id"], unique=False)
    op.create_table(
        "kpi_items",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("objective_id", sa.Uuid(), nullable=False),
        sa.Column("name", sa.String(length=300), nullable=False),
        sa.Column("how_measured", sa.Text(), nullable=True),
        sa.Column("unit", sa.String(length=40), nullable=False),
        sa.Column(
            "direction",
            sa.Enum("up", "down", name="kpidirection", native_enum=False, length=10),
            nullable=False,
        ),
        sa.Column(
            "aggregation",
            sa.Enum("average", "sum", "last", name="kpiaggregation", native_enum=False, length=10),
            nullable=False,
        ),
        sa.Column("weight", sa.Numeric(precision=6, scale=2), nullable=False),
        sa.Column("target", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("monthly_plan", sa.Text(), nullable=True),
        sa.Column("pic_user_id", sa.Uuid(), nullable=True),
        sa.Column("pic_label", sa.String(length=120), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column(
            "review_status",
            sa.Enum(
                "pending",
                "approved",
                "revise",
                name="itemreviewstatus",
                native_enum=False,
                length=10,
            ),
            nullable=False,
        ),
        sa.Column("review_note", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["objective_id"],
            ["kpi_objectives.id"],
        ),
        sa.ForeignKeyConstraint(
            ["pic_user_id"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_kpi_items_objective_id"), "kpi_items", ["objective_id"], unique=False)
    op.create_index(op.f("ix_kpi_items_tenant_id"), "kpi_items", ["tenant_id"], unique=False)
    op.create_table(
        "kpi_review_actions",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("review_id", sa.Uuid(), nullable=False),
        sa.Column("title", sa.String(length=300), nullable=False),
        sa.Column("pic_label", sa.String(length=120), nullable=True),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("is_done", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["review_id"],
            ["kpi_reviews.id"],
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_kpi_review_actions_review_id"), "kpi_review_actions", ["review_id"], unique=False
    )
    op.create_index(
        op.f("ix_kpi_review_actions_tenant_id"), "kpi_review_actions", ["tenant_id"], unique=False
    )
    op.create_table(
        "kpi_activities",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("period_id", sa.Uuid(), nullable=False),
        sa.Column("objective_id", sa.Uuid(), nullable=True),
        sa.Column("item_id", sa.Uuid(), nullable=True),
        sa.Column("actor_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(length=40), nullable=False),
        sa.Column("detail", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["actor_id"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["kpi_items.id"],
        ),
        sa.ForeignKeyConstraint(
            ["objective_id"],
            ["kpi_objectives.id"],
        ),
        sa.ForeignKeyConstraint(
            ["period_id"],
            ["kpi_periods.id"],
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_kpi_activities_objective_id"), "kpi_activities", ["objective_id"], unique=False
    )
    op.create_index(
        op.f("ix_kpi_activities_period_id"), "kpi_activities", ["period_id"], unique=False
    )
    op.create_index(
        op.f("ix_kpi_activities_tenant_id"), "kpi_activities", ["tenant_id"], unique=False
    )
    op.create_table(
        "kpi_checkins",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("item_id", sa.Uuid(), nullable=False),
        sa.Column("month", sa.Integer(), nullable=False),
        sa.Column("plan_value", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("actual_value", sa.Numeric(precision=18, scale=4), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("evidence_url", sa.String(length=500), nullable=True),
        sa.Column("is_late", sa.Boolean(), nullable=False),
        sa.Column("submitted_by", sa.Uuid(), nullable=True),
        sa.Column(
            "submitted_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("tenant_id", sa.Uuid(), nullable=False),
        sa.ForeignKeyConstraint(
            ["item_id"],
            ["kpi_items.id"],
        ),
        sa.ForeignKeyConstraint(
            ["submitted_by"],
            ["users.id"],
        ),
        sa.ForeignKeyConstraint(
            ["tenant_id"],
            ["tenants.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("tenant_id", "item_id", "month", name="uq_kpi_checkin"),
    )
    op.create_index(op.f("ix_kpi_checkins_item_id"), "kpi_checkins", ["item_id"], unique=False)
    op.create_index(op.f("ix_kpi_checkins_tenant_id"), "kpi_checkins", ["tenant_id"], unique=False)

    if not _is_pg():
        return
    for table in TABLES:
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
        for table in TABLES:
            op.execute(sa.text(f"DROP POLICY IF EXISTS tenant_isolation ON {table}"))
    for table in (
        "kpi_review_actions",
        "kpi_reviews",
        "kpi_activities",
        "kpi_checkins",
        "kpi_items",
        "kpi_objectives",
        "kpi_periods",
        "kpi_departments",
        "kpi_settings",
    ):
        op.drop_table(table)
