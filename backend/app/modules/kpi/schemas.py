from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from app.modules.kpi.models import (
    ItemReviewStatus,
    KpiAggregation,
    KpiDirection,
    KpiVisibility,
    ObjectiveStatus,
    ReviewStatus,
)
from pydantic import BaseModel, Field, field_validator

Band = Literal["green", "yellow", "red"]
# Batas kolom Numeric(18, 4).
Value = Annotated[Decimal, Field(ge=Decimal(-(10**13)), le=Decimal(10**13))]
SortOrder = Annotated[int, Field(ge=0, le=10_000)]


# ---------- Pengaturan & peran ----------


class KpiSettingsOut(BaseModel):
    coordinator_user_id: UUID | None
    coordinator_name: str | None = None
    director_user_ids: list[UUID]
    director_names: list[str] = []
    checkin_deadline_day: int
    kpi_green_min: Decimal
    kpi_yellow_min: Decimal
    dept_green_min: Decimal
    dept_yellow_min: Decimal
    max_achievement_pct: Decimal
    min_kpis: int
    max_kpis: int
    visibility: KpiVisibility


class KpiSettingsIn(BaseModel):
    coordinator_user_id: UUID | None = None
    director_user_ids: list[UUID] = []
    checkin_deadline_day: int = Field(5, ge=1, le=28)
    kpi_green_min: Decimal = Field(Decimal("100"), ge=0, le=1000)
    kpi_yellow_min: Decimal = Field(Decimal("90"), ge=0, le=1000)
    dept_green_min: Decimal = Field(Decimal("95"), ge=0, le=1000)
    dept_yellow_min: Decimal = Field(Decimal("85"), ge=0, le=1000)
    max_achievement_pct: Decimal = Field(Decimal("100"), ge=1, le=1000)
    min_kpis: int = Field(4, ge=1, le=20)
    max_kpis: int = Field(5, ge=1, le=20)
    visibility: KpiVisibility = KpiVisibility.all


class KpiMeOut(BaseModel):
    user_id: UUID
    full_name: str
    is_admin: bool
    is_coordinator: bool
    is_director: bool
    head_department_ids: list[UUID]
    settings: KpiSettingsOut


class PersonOut(BaseModel):
    id: UUID
    full_name: str


# ---------- Departemen & periode ----------


class DepartmentIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    head_user_id: UUID | None = None
    sort_order: SortOrder = 0
    is_active: bool = True


class DepartmentOut(BaseModel):
    id: UUID
    name: str
    head_user_id: UUID | None
    head_name: str | None
    sort_order: int
    is_active: bool


class PeriodIn(BaseModel):
    year: int = Field(ge=2000, le=2100)
    name: str | None = Field(None, max_length=120)
    company_goal: str | None = None
    submission_deadline: date | None = None


class PeriodUpdate(BaseModel):
    name: str | None = Field(None, max_length=120)
    company_goal: str | None = None
    submission_deadline: date | None = None
    is_closed: bool | None = None


class PeriodOut(BaseModel):
    id: UUID
    year: int
    name: str
    company_goal: str | None
    submission_deadline: date | None
    is_closed: bool


# ---------- Sasaran & KPI ----------


class ObjectiveIn(BaseModel):
    department_id: UUID
    title: str = Field(min_length=1, max_length=300)


class ObjectiveUpdate(BaseModel):
    title: str = Field(min_length=1, max_length=300)


class ItemIn(BaseModel):
    name: str = Field(min_length=1, max_length=300)
    how_measured: str | None = None
    unit: str = Field("%", min_length=1, max_length=40)
    direction: KpiDirection = KpiDirection.up
    aggregation: KpiAggregation = KpiAggregation.average
    weight: Decimal = Field(ge=0, le=100)
    target: Value
    monthly_plan: list[Value | None] | None = None
    pic_user_id: UUID | None = None
    pic_label: str | None = Field(None, max_length=120)
    sort_order: SortOrder = 0

    @field_validator("monthly_plan")
    @classmethod
    def _twelve(cls, v: list[Decimal | None] | None) -> list[Decimal | None] | None:
        if v is not None and len(v) != 12:
            raise ValueError("Rencana bulanan harus 12 nilai (Jan-Des)")
        return v


class ItemUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=300)
    how_measured: str | None = None
    unit: str | None = Field(None, min_length=1, max_length=40)
    direction: KpiDirection | None = None
    aggregation: KpiAggregation | None = None
    weight: Decimal | None = Field(None, ge=0, le=100)
    target: Value | None = None
    monthly_plan: list[Value | None] | None = None
    pic_user_id: UUID | None = None
    pic_label: str | None = Field(None, max_length=120)
    sort_order: SortOrder | None = None

    @field_validator("monthly_plan")
    @classmethod
    def _twelve(cls, v: list[Decimal | None] | None) -> list[Decimal | None] | None:
        if v is not None and len(v) != 12:
            raise ValueError("Rencana bulanan harus 12 nilai (Jan-Des)")
        return v


class CheckinOut(BaseModel):
    month: int
    plan_value: Decimal
    actual_value: Decimal
    ratio: Decimal
    band: Band | None
    note: str | None
    evidence_url: str | None
    is_late: bool
    submitted_by_name: str | None
    submitted_at: datetime
    updated_at: datetime | None


class ItemOut(BaseModel):
    id: UUID
    objective_id: UUID
    name: str
    how_measured: str | None
    unit: str
    direction: KpiDirection
    aggregation: KpiAggregation
    weight: Decimal
    target: Decimal
    monthly_plan: list[Decimal | None]
    plans: list[Decimal]  # rencana efektif 12 bulan
    pic_user_id: UUID | None
    pic_label: str | None
    pic_name: str | None
    sort_order: int
    review_status: ItemReviewStatus
    review_note: str | None
    checkins: list[CheckinOut]
    ytd_ratio: Decimal | None
    ytd_band: Band | None
    ytd_actual: Decimal | None
    ytd_plan: Decimal | None
    can_checkin: bool


class ActivityOut(BaseModel):
    id: UUID
    action: str
    detail: str | None
    actor_name: str | None
    item_name: str | None
    department_name: str | None = None
    created_at: datetime


class CheckRow(BaseModel):
    key: str
    label: str
    ok: bool


class ObjectiveOut(BaseModel):
    id: UUID
    period_id: UUID
    department_id: UUID
    department_name: str
    head_user_id: UUID | None
    head_name: str | None
    title: str
    status: ObjectiveStatus
    return_note: str | None
    submitted_at: datetime | None
    submitted_by_name: str | None
    reviewed_at: datetime | None
    reviewed_by_name: str | None
    locked_at: datetime | None
    locked_by_name: str | None
    total_weight: Decimal
    items: list[ItemOut]
    checks: list[CheckRow]
    can_edit: bool
    can_submit: bool
    can_review: bool
    can_lock: bool
    can_unlock: bool
    monthly_scores: list[Decimal | None]
    ytd_score: Decimal | None
    ytd_band: Band | None
    ytd_coverage: Decimal
    activities: list[ActivityOut]


class ItemReviewIn(BaseModel):
    item_id: UUID
    status: ItemReviewStatus
    note: str | None = None


class ReviewDecisionIn(BaseModel):
    decision: Literal["approve", "return"]
    note: str | None = None
    items: list[ItemReviewIn] = []


class NoteIn(BaseModel):
    note: str | None = None


class CheckinIn(BaseModel):
    actual_value: Value
    note: str | None = None
    evidence_url: str | None = Field(None, max_length=500)

    @field_validator("evidence_url")
    @classmethod
    def _http(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip()
        if not v:
            return None
        if not (v.startswith("https://") or v.startswith("http://")):
            raise ValueError("Bukti harus berupa tautan http(s)")
        return v


# ---------- Papan sasaran / dashboard ----------


class BoardItemOut(BaseModel):
    item_id: UUID
    name: str
    department_name: str
    pic_name: str | None
    ratio: Decimal | None
    band: Band | None
    month: int | None
    note: str | None


class BoardDeptOut(BaseModel):
    department_id: UUID
    department_name: str
    head_user_id: UUID | None
    head_name: str | None
    objective_id: UUID | None
    objective_title: str | None
    status: ObjectiveStatus | None
    kpi_count: int
    total_weight: Decimal
    monthly_scores: list[Decimal | None]
    ytd_score: Decimal | None
    ytd_band: Band | None
    ytd_coverage: Decimal
    band_counts: dict[str, int]
    missing_checkins: int
    is_mine: bool


class BoardOut(BaseModel):
    period: PeriodOut
    company_score: Decimal | None
    company_band: Band | None
    company_monthly: list[Decimal | None]
    band_counts: dict[str, int]
    last_month: int  # bulan terakhir yang sudah wajib check-in (0 = belum ada)
    checkin_deadline: date | None  # batas check-in untuk bulan berjalan
    departments: list[BoardDeptOut]
    red_items: list[BoardItemOut]
    activities: list[ActivityOut]


# ---------- Review kuartalan ----------


class ReviewItemRow(BaseModel):
    item_id: UUID
    name: str
    unit: str
    direction: KpiDirection
    weight: Decimal
    plan: Decimal | None
    actual: Decimal | None
    ratio: Decimal | None
    capped: Decimal | None
    band: Band | None
    score: Decimal | None


class ReviewActionIn(BaseModel):
    title: str = Field(min_length=1, max_length=300)
    pic_label: str | None = Field(None, max_length=120)
    due_date: date | None = None
    is_done: bool = False


class ReviewActionUpdate(BaseModel):
    title: str | None = Field(None, min_length=1, max_length=300)
    pic_label: str | None = Field(None, max_length=120)
    due_date: date | None = None
    is_done: bool | None = None


class ReviewActionOut(BaseModel):
    id: UUID
    title: str
    pic_label: str | None
    due_date: date | None
    is_done: bool


class ReviewNotesIn(BaseModel):
    went_well: str | None = None
    obstacles: str | None = None
    decisions: str | None = None


class ReviewOut(BaseModel):
    review_id: UUID | None
    department_id: UUID
    department_name: str
    head_name: str | None
    objective_title: str | None
    quarter: int
    live_score: Decimal | None
    score: Decimal | None  # skor resmi: beku bila disetujui, live bila belum
    band: Band | None
    coverage: Decimal
    previous_score: Decimal | None
    status: ReviewStatus
    went_well: str | None
    obstacles: str | None
    decisions: str | None
    approved_by_name: str | None
    approved_at: datetime | None
    rows: list[ReviewItemRow]
    actions: list[ReviewActionOut]
    can_edit: bool
    can_approve: bool
