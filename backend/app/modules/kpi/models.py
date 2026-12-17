"""KPI & Sasaran — modul pencatatan, pemantauan, dan review KPI per departemen.

Alur setahun (mengikuti mockup "Mockup alur KPI 2027 SPC", Des 2026, versi
terinspirasi SunFish + ClickUp):

1. **Susun** — head departemen menurunkan sasaran perusahaan (per periode)
   jadi satu sasaran departemen (`KpiObjective`) berisi beberapa KPI
   (`KpiItem`) dengan bobot, target, arah, dan PIC.
2. **Persetujuan** — head mengajukan -> koordinator KPI mereview (bisa
   mengembalikan per KPI) -> direksi mengunci. Setelah terkunci, target tidak
   bisa diubah kecuali direksi membuka kuncinya (tercatat di riwayat).
3. **Check-in bulanan** — PIC/head mengisi angka aktual tiap bulan
   (`KpiCheckin`), status warna dihitung otomatis dari target.
4. **Dashboard** — skor departemen & perusahaan dihitung dari check-in.
5. **Review kuartalan** — `KpiReview` per departemen per kuartal + tindak
   lanjut (`KpiReviewAction`), skor dikunci saat direksi menyetujui.

Semua angka aturan (batas warna, batas tanggal check-in, jumlah KPI, plafon
capaian) disimpan di `KpiSettings` per tenant — bukan konstanta di kode —
karena angka di mockup hanya contoh yang belum dikonfirmasi.
"""

from __future__ import annotations

import enum
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID, uuid4

from app.core.database import Base
from app.core.tenancy import TenantMixin
from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.sql import func


class ObjectiveStatus(str, enum.Enum):
    draft = "draft"
    submitted = "submitted"  # diajukan head, menunggu koordinator
    reviewed = "reviewed"  # lolos koordinator, menunggu direksi
    locked = "locked"  # dikunci direksi, siap check-in
    returned = "returned"  # dikembalikan untuk diperbaiki (bisa diedit lagi)


class KpiDirection(str, enum.Enum):
    up = "up"  # makin besar makin baik
    down = "down"  # makin kecil makin baik (turnover, umur piutang)


class KpiAggregation(str, enum.Enum):
    """Cara menggabungkan angka bulanan jadi angka kuartal/tahun berjalan."""

    average = "average"  # persentase/rasio: rata-rata bulan
    sum = "sum"  # jumlah (klien baru, proposal): dijumlah
    last = "last"  # posisi akhir (database kandidat): bulan terakhir


class ItemReviewStatus(str, enum.Enum):
    pending = "pending"
    approved = "approved"
    revise = "revise"


class ReviewStatus(str, enum.Enum):
    draft = "draft"
    approved = "approved"


class KpiVisibility(str, enum.Enum):
    all = "all"  # semua staf melihat semua departemen
    own = "own"  # head/PIC hanya melihat departemennya; koordinator & direksi semua


class KpiSettings(TenantMixin, Base):
    """Aturan KPI satu tenant (satu baris per tenant)."""

    __tablename__ = "kpi_settings"
    __table_args__ = (UniqueConstraint("tenant_id", name="uq_kpi_settings_tenant"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    coordinator_user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    # Daftar UUID (JSON) user yang mengunci KPI & menyetujui skor kuartal.
    director_user_ids: Mapped[str] = mapped_column(Text, default="[]")
    checkin_deadline_day: Mapped[int] = mapped_column(Integer, default=5)
    kpi_green_min: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("100"))
    kpi_yellow_min: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("90"))
    dept_green_min: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("95"))
    dept_yellow_min: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("85"))
    max_achievement_pct: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("100"))
    min_kpis: Mapped[int] = mapped_column(Integer, default=4)
    max_kpis: Mapped[int] = mapped_column(Integer, default=5)
    visibility: Mapped[KpiVisibility] = mapped_column(
        Enum(KpiVisibility, native_enum=False, length=10), default=KpiVisibility.all
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )


class KpiDepartment(TenantMixin, Base):
    """Departemen internal pemilik KPI (bukan karyawan outsourcing di HRD)."""

    __tablename__ = "kpi_departments"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(120))
    head_user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class KpiPeriod(TenantMixin, Base):
    """Satu tahun KPI (mis. 2027) dengan sasaran perusahaannya."""

    __tablename__ = "kpi_periods"
    __table_args__ = (UniqueConstraint("tenant_id", "year", name="uq_kpi_periods_year"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    year: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String(120))
    company_goal: Mapped[str | None] = mapped_column(Text)
    submission_deadline: Mapped[date | None] = mapped_column(Date)
    is_closed: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class KpiObjective(TenantMixin, Base):
    """Sasaran satu departemen dalam satu periode — unit persetujuan."""

    __tablename__ = "kpi_objectives"
    __table_args__ = (
        UniqueConstraint("tenant_id", "period_id", "department_id", name="uq_kpi_objective_dept"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    period_id: Mapped[UUID] = mapped_column(ForeignKey("kpi_periods.id"), index=True)
    department_id: Mapped[UUID] = mapped_column(ForeignKey("kpi_departments.id"), index=True)
    title: Mapped[str] = mapped_column(String(300))
    status: Mapped[ObjectiveStatus] = mapped_column(
        Enum(ObjectiveStatus, native_enum=False, length=20), default=ObjectiveStatus.draft
    )
    return_note: Mapped[str | None] = mapped_column(Text)
    submitted_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    locked_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    locked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class KpiItem(TenantMixin, Base):
    __tablename__ = "kpi_items"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    objective_id: Mapped[UUID] = mapped_column(ForeignKey("kpi_objectives.id"), index=True)
    name: Mapped[str] = mapped_column(String(300))
    how_measured: Mapped[str | None] = mapped_column(Text)
    unit: Mapped[str] = mapped_column(String(40), default="%")
    direction: Mapped[KpiDirection] = mapped_column(
        Enum(KpiDirection, native_enum=False, length=10), default=KpiDirection.up
    )
    aggregation: Mapped[KpiAggregation] = mapped_column(
        Enum(KpiAggregation, native_enum=False, length=10), default=KpiAggregation.average
    )
    weight: Mapped[Decimal] = mapped_column(Numeric(6, 2), default=Decimal("0"))
    # Target tahunan. Rencana bulanan default diturunkan dari sini (lihat
    # `scoring.plan_for_month`) kecuali `monthly_plan` diisi.
    target: Mapped[Decimal] = mapped_column(Numeric(18, 4), default=Decimal("0"))
    # JSON list 12 angka (string) atau null per bulan; null = pakai default.
    monthly_plan: Mapped[str | None] = mapped_column(Text)
    pic_user_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    pic_label: Mapped[str | None] = mapped_column(String(120))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    review_status: Mapped[ItemReviewStatus] = mapped_column(
        Enum(ItemReviewStatus, native_enum=False, length=10), default=ItemReviewStatus.pending
    )
    review_note: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class KpiCheckin(TenantMixin, Base):
    """Angka aktual satu KPI untuk satu bulan."""

    __tablename__ = "kpi_checkins"
    __table_args__ = (UniqueConstraint("tenant_id", "item_id", "month", name="uq_kpi_checkin"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    item_id: Mapped[UUID] = mapped_column(ForeignKey("kpi_items.id"), index=True)
    month: Mapped[int] = mapped_column(Integer)
    plan_value: Mapped[Decimal] = mapped_column(Numeric(18, 4))
    actual_value: Mapped[Decimal] = mapped_column(Numeric(18, 4))
    note: Mapped[str | None] = mapped_column(Text)
    evidence_url: Mapped[str | None] = mapped_column(String(500))
    is_late: Mapped[bool] = mapped_column(Boolean, default=False)
    submitted_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    submitted_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class KpiActivity(TenantMixin, Base):
    """Riwayat: pengajuan, review, kunci, check-in, perubahan setelah kunci."""

    __tablename__ = "kpi_activities"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    period_id: Mapped[UUID] = mapped_column(ForeignKey("kpi_periods.id"), index=True)
    objective_id: Mapped[UUID | None] = mapped_column(ForeignKey("kpi_objectives.id"), index=True)
    item_id: Mapped[UUID | None] = mapped_column(ForeignKey("kpi_items.id"))
    actor_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(40))
    detail: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class KpiReview(TenantMixin, Base):
    """Catatan review kuartalan satu departemen."""

    __tablename__ = "kpi_reviews"
    __table_args__ = (
        UniqueConstraint(
            "tenant_id", "period_id", "department_id", "quarter", name="uq_kpi_review_quarter"
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    period_id: Mapped[UUID] = mapped_column(ForeignKey("kpi_periods.id"), index=True)
    department_id: Mapped[UUID] = mapped_column(ForeignKey("kpi_departments.id"), index=True)
    quarter: Mapped[int] = mapped_column(Integer)
    went_well: Mapped[str | None] = mapped_column(Text)
    obstacles: Mapped[str | None] = mapped_column(Text)
    decisions: Mapped[str | None] = mapped_column(Text)
    status: Mapped[ReviewStatus] = mapped_column(
        Enum(ReviewStatus, native_enum=False, length=10), default=ReviewStatus.draft
    )
    # Skor dibekukan saat direksi menyetujui (check-in yang diubah sesudahnya
    # tidak mengubah skor kuartal yang sudah disahkan).
    approved_score: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    approved_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class KpiReviewAction(TenantMixin, Base):
    __tablename__ = "kpi_review_actions"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    review_id: Mapped[UUID] = mapped_column(ForeignKey("kpi_reviews.id"), index=True)
    title: Mapped[str] = mapped_column(String(300))
    pic_label: Mapped[str | None] = mapped_column(String(120))
    due_date: Mapped[date | None] = mapped_column(Date)
    is_done: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
