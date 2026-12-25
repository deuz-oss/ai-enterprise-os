import json
from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_validator

from app.core.validation import CurrencyCode, HexColor, Money
from app.modules.presales.models import (
    ActivityType,
    AgreementStatus,
    FieldEntity,
    FieldType,
    LeadStage,
    QuotationStatus,
)


class TemplateFieldDef(BaseModel):
    """Satu baris `field_schema` template dokumen (Quotation/Agreement/JO)."""

    key: str
    label: str
    type: str = "text"  # text | textarea | number | date
    # Peran harga (template quotation saja) untuk pengaman margin -- lihat
    # presales/pricing.py. None = field biasa.
    role: (
        Literal[
            "base_salary",
            "allowance",
            "management_fee_pct",
            "management_fee_amount",
            "price_per_head",
            "headcount",
        ]
        | None
    ) = None


class QuotationTemplateCreate(BaseModel):
    name: str
    field_schema: list[TemplateFieldDef]
    footer_text: str | None = None
    accent_color: HexColor = "#0f172a"


class QuotationTemplateUpdate(BaseModel):
    name: str | None = None
    field_schema: list[TemplateFieldDef] | None = None
    footer_text: str | None = None
    accent_color: HexColor | None = None
    is_active: bool | None = None


class QuotationTemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    field_schema: list[TemplateFieldDef]
    footer_text: str | None
    accent_color: str
    is_active: bool
    created_at: datetime
    updated_at: datetime

    @field_validator("field_schema", mode="before")
    @classmethod
    def _parse_field_schema(cls, v: object) -> object:
        # Kolom ORM-nya Text (JSON string) -- parse balik jadi list di sini
        # supaya response API tetap objek terstruktur, bukan string mentah.
        return json.loads(v) if isinstance(v, str) else v


class ContactCreate(BaseModel):
    name: str
    department: str | None = None
    email: str | None = None
    phone: str | None = None
    linkedin_url: str | None = None
    is_primary: bool = False


class ContactUpdate(BaseModel):
    name: str | None = None
    department: str | None = None
    email: str | None = None
    phone: str | None = None
    linkedin_url: str | None = None
    is_primary: bool | None = None


class ContactOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    company_id: UUID
    name: str
    department: str | None
    email: str | None
    phone: str | None
    linkedin_url: str | None
    is_primary: bool
    created_at: datetime


class CompanyCreate(BaseModel):
    name: str
    industry: str | None = None
    size: str | None = None
    source: str = "manual"


class CompanyUpdate(BaseModel):
    name: str | None = None
    industry: str | None = None
    size: str | None = None


class CompanyOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    industry: str | None
    size: str | None
    source: str
    created_at: datetime
    contacts: list[ContactOut] = []


class PricingCheckIn(BaseModel):
    template_id: UUID
    field_values: dict[str, str | int | float]
    lead_id: UUID | None = None


class PricingFinding(BaseModel):
    severity: str  # high | medium | info
    kind: str
    message: str


class PricingPerHead(BaseModel):
    base_salary: float
    allowance: float
    bpjs_employer: float
    cost: float
    fee: float | None
    price: float
    margin: float
    margin_pct: float | None


class PricingMonthly(BaseModel):
    headcount: int
    price: float
    cost: float
    margin: float


class PricingHistory(BaseModel):
    count: int
    last_fee_pct: float
    median_fee_pct: float


class PricingCheckOut(BaseModel):
    """Pengaman margin quotation -- deterministik, hanya peringatan."""

    applicable: bool  # template punya peran gaji + harga/fee
    roles: dict[str, str]  # role -> key field
    per_head: PricingPerHead | None
    monthly: PricingMonthly | None
    history: PricingHistory | None
    min_margin_pct: float
    findings: list[PricingFinding]


class QuotationCreate(BaseModel):
    lead_id: UUID
    template_id: UUID
    field_values: dict[str, str | int | float]


class QuotationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    lead_id: UUID
    template_id: UUID
    field_values: dict[str, str | int | float]
    status: QuotationStatus
    approved_by: UUID | None
    approved_at: datetime | None
    rejection_note: str | None
    sent_at: datetime | None
    created_at: datetime
    updated_at: datetime

    @field_validator("field_values", mode="before")
    @classmethod
    def _parse_field_values(cls, v: object) -> object:
        return json.loads(v) if isinstance(v, str) else v


class QuotationRejectIn(BaseModel):
    note: str


class AgreementTemplateCreate(BaseModel):
    name: str
    field_schema: list[TemplateFieldDef]
    footer_text: str | None = None


class AgreementTemplateUpdate(BaseModel):
    name: str | None = None
    field_schema: list[TemplateFieldDef] | None = None
    footer_text: str | None = None
    is_active: bool | None = None


class AgreementTemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    field_schema: list[TemplateFieldDef]
    footer_text: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    @field_validator("field_schema", mode="before")
    @classmethod
    def _parse_field_schema(cls, v: object) -> object:
        return json.loads(v) if isinstance(v, str) else v


class AgreementCreate(BaseModel):
    lead_id: UUID
    template_id: UUID
    field_values: dict[str, str | int | float]


class AgreementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    lead_id: UUID
    template_id: UUID
    field_values: dict[str, str | int | float]
    status: AgreementStatus
    reviewed_by: UUID | None
    reviewed_at: datetime | None
    review_note: str | None
    sent_at: datetime | None
    signed_at: datetime | None
    created_at: datetime
    updated_at: datetime

    @field_validator("field_values", mode="before")
    @classmethod
    def _parse_field_values(cls, v: object) -> object:
        return json.loads(v) if isinstance(v, str) else v


class AgreementDeclineIn(BaseModel):
    note: str


class AgreementSendIn(BaseModel):
    signer_name: str
    signer_email: str


class QuotationEmailIn(BaseModel):
    to_email: str | None = None


class AgreementEmailIn(BaseModel):
    to_email: str | None = None


class LeadCreate(BaseModel):
    # Salah satu wajib: `company_id` (perusahaan sudah ada) ATAU
    # `company_name` (buat perusahaan baru inline -- kasus paling umum).
    # `contact_*` dipakai untuk membuat Contact utama pertama saat
    # perusahaan baru dibuat inline; diabaikan kalau `company_id` diisi
    # (tambah kontak lewat endpoint /companies/{id}/contacts terpisah).
    company_id: UUID | None = None
    company_name: str | None = None
    industry: str | None = None
    contact_name: str | None = None
    contact_phone: str | None = None
    contact_email: str | None = None
    estimated_headcount: int | None = None
    estimated_value: Money | None = None
    # Fase 46 -- multi-currency. `currency` default "IDR" (perilaku lama
    # tidak berubah kalau tidak diisi); `fx_rate_to_idr` cuma relevan kalau
    # currency bukan IDR, divalidasi di service layer (harus > 0).
    currency: CurrencyCode = "IDR"
    fx_rate_to_idr: float | None = None
    stage: LeadStage = LeadStage.lead
    notes: str | None = None

    @field_validator("currency")
    @classmethod
    def _uppercase_currency(cls, v: str) -> str:
        return v.upper()


class LeadUpdate(BaseModel):
    company_id: UUID | None = None
    estimated_headcount: int | None = None
    estimated_value: Money | None = None
    currency: CurrencyCode | None = None
    fx_rate_to_idr: float | None = None
    stage: LeadStage | None = None
    notes: str | None = None
    # Pemilik deal (§1.8 kartu Kanban) -- kolom `owner_id` sudah ada di model
    # sejak awal, baru diekspos lewat schema di sini (Fase 28 redesign).
    owner_id: UUID | None = None
    # Fase 42 -- target closing manual staf. `closed_reason` cuma bermakna
    # saat stage deal/gagal, tapi tidak divalidasi wajib di sini supaya alur
    # drag-drop Kanban (yang tidak mengumpulkan alasan) tidak terblokir --
    # staf isi lewat panel detail setelahnya.
    expected_close_date: date | None = None
    closed_reason: str | None = None

    @field_validator("currency")
    @classmethod
    def _uppercase_currency(cls, v: str | None) -> str | None:
        return v.upper() if v else v


class LeadOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    company_id: UUID
    company_name: str
    industry: str | None
    contact_name: str | None
    contact_phone: str | None
    contact_email: str | None
    estimated_headcount: int | None
    estimated_value: float | None
    currency: str
    fx_rate_to_idr: float
    estimated_value_idr: float
    stage: LeadStage
    owner_id: UUID | None = None
    owner_name: str | None = None
    company_source: str
    notes: str | None
    expected_close_date: date | None = None
    stage_changed_at: datetime | None = None
    closed_reason: str | None = None
    last_activity_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class LeadContactCreate(BaseModel):
    contact_id: UUID
    role: str | None = None


class LeadContactUpdate(BaseModel):
    role: str | None = None


class LeadContactOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    lead_id: UUID
    role: str | None
    created_at: datetime
    contact: ContactOut


class CustomFieldOptionIn(BaseModel):
    label: str


class CustomFieldOptionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    label: str
    position: int


class CustomFieldDefinitionCreate(BaseModel):
    entity: FieldEntity
    key: str
    label: str
    field_type: FieldType
    is_required: bool = False
    position: int = 0
    options: list[CustomFieldOptionIn] = []


class CustomFieldDefinitionUpdate(BaseModel):
    label: str | None = None
    is_required: bool | None = None
    position: int | None = None
    options: list[CustomFieldOptionIn] | None = None


class CustomFieldDefinitionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    entity: FieldEntity
    key: str
    label: str
    field_type: FieldType
    is_required: bool
    position: int
    options: list[CustomFieldOptionOut] = []


class CustomFieldValueIn(BaseModel):
    entity: FieldEntity
    entity_id: UUID
    field_definition_id: UUID
    value: str | None = None


class CustomFieldValueOut(BaseModel):
    field_definition_id: UUID
    key: str
    label: str
    field_type: FieldType
    value: str | None


class LeadImportRowFailure(BaseModel):
    row: int
    company_name: str
    error: str


class LeadImportResultOut(BaseModel):
    companies_created: int
    leads_created: int
    failed: list[LeadImportRowFailure]


class ActivityCreate(BaseModel):
    activity_type: ActivityType = ActivityType.note
    content: str
    due_at: datetime | None = None


class ActivityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    activity_type: ActivityType
    content: str
    due_at: datetime | None
    completed_at: datetime | None
    created_at: datetime


class ActivityCompleteIn(BaseModel):
    completed: bool = True


class LeadTaskOut(BaseModel):
    """Fase 43 -- baris daftar 'tugas jatuh tempo' lintas lead (dashboard
    follow-up), gabungan `LeadActivity` + info lead/company secukupnya
    supaya frontend tidak perlu fetch terpisah per baris."""

    id: UUID
    lead_id: UUID
    company_name: str
    activity_type: ActivityType
    content: str
    due_at: datetime
    completed_at: datetime | None
    owner_name: str | None = None


class FunnelStage(BaseModel):
    stage: LeadStage
    count: int
    total_estimated_value: float


class FunnelStats(BaseModel):
    stages: list[FunnelStage]
    total_leads: int
    won_leads: int
    lost_leads: int


class SavedLeadViewCreate(BaseModel):
    name: str
    filters: dict[str, str]
    is_shared: bool = False


class SavedLeadViewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    filters: dict[str, str]
    is_shared: bool
    created_by: UUID
    creator_name: str
    created_at: datetime

    @field_validator("filters", mode="before")
    @classmethod
    def _parse_filters(cls, v: object) -> object:
        return json.loads(v) if isinstance(v, str) else v


class SuppressedContactCreate(BaseModel):
    company_id: UUID | None = None
    contact_id: UUID | None = None
    reason: str


class SuppressedContactOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    company_id: UUID | None
    contact_id: UUID | None
    label: str
    reason: str
    created_by: UUID
    creator_name: str
    created_at: datetime
