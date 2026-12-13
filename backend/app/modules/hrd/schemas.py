import json
import re
from datetime import date, datetime, time
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, computed_field, field_validator

from app.modules.hrd.models import (
    ContractSignStatus,
    ContractType,
    EmployeeStatus,
    EmploymentType,
    HrDocumentType,
    MaritalStatus,
    MovementType,
    OnboardingInviteStatus,
    WarningLetterType,
)

_SEPARATORS = re.compile(r"[\s.\-()/]")


def _blank_to_none(v: object) -> object:
    if isinstance(v, str) and not v.strip():
        return None
    return v


def validate_ktp(v: str | None) -> str | None:
    """NIK/KTP = tepat 16 digit; spasi/titik/strip pemisah boleh."""
    v = _blank_to_none(v)  # type: ignore[assignment]
    if v is None:
        return None
    if not re.fullmatch(r"\d{16}", _SEPARATORS.sub("", v)):
        raise ValueError("No. KTP harus 16 digit angka")
    return v.strip()


def validate_npwp(v: str | None) -> str | None:
    """NPWP = 15 digit (format lama) atau 16 digit (NIK/format baru)."""
    v = _blank_to_none(v)  # type: ignore[assignment]
    if v is None:
        return None
    if not re.fullmatch(r"\d{15,16}", _SEPARATORS.sub("", v)):
        raise ValueError("No. NPWP harus 15 atau 16 digit angka")
    return v.strip()


def validate_phone(v: str | None) -> str | None:
    """Nomor telepon: angka (boleh diawali +, spasi/strip pemisah), 8-15 digit."""
    v = _blank_to_none(v)  # type: ignore[assignment]
    if v is None:
        return None
    digits = _SEPARATORS.sub("", v)
    if not re.fullmatch(r"\+?\d{8,15}", digits):
        raise ValueError("No. telepon harus berupa angka 8-15 digit")
    return v.strip()


class _IdentityFields(BaseModel):
    """Validasi bersama KTP/NPWP/telepon untuk create/update/onboarding."""

    @field_validator("ktp_no", mode="before", check_fields=False)
    @classmethod
    def _check_ktp(cls, v: object) -> object:
        return validate_ktp(v) if isinstance(v, str) else v

    @field_validator("npwp_no", mode="before", check_fields=False)
    @classmethod
    def _check_npwp(cls, v: object) -> object:
        return validate_npwp(v) if isinstance(v, str) else v

    @field_validator("phone", mode="before", check_fields=False)
    @classmethod
    def _check_phone(cls, v: object) -> object:
        return validate_phone(v) if isinstance(v, str) else v


class EmployeeCreate(_IdentityFields):
    full_name: str
    employee_no: str | None = None
    placement_id: UUID | None = None
    ktp_no: str | None = None
    npwp_no: str | None = None
    bpjs_kesehatan_no: str | None = None
    bpjs_ketenagakerjaan_no: str | None = None
    phone: str | None = None
    email: str | None = None
    birthdate: date | None = None
    birthplace: str | None = None
    gender: str | None = None
    kk_no: str | None = None
    religion: str | None = None
    blood_type: str | None = None
    education: str | None = None
    current_position: str | None = None
    address: str | None = None
    bank_name: str | None = None
    bank_account: str | None = None
    join_date: date | None = None
    marital_status: MaritalStatus | None = None
    dependents: int = 0
    base_salary: float = Field(0, ge=0)
    jkk_risk_category: int | None = None
    employment_type: EmploymentType = EmploymentType.eksternal
    grade: str | None = None
    level: str | None = None
    division: str | None = None
    position: str | None = None
    citizen_address: dict = {}
    residential_address: dict = {}


class EmployeeUpdate(_IdentityFields):
    full_name: str | None = None
    employee_no: str | None = None
    ktp_no: str | None = None
    npwp_no: str | None = None
    bpjs_kesehatan_no: str | None = None
    bpjs_ketenagakerjaan_no: str | None = None
    phone: str | None = None
    email: str | None = None
    birthdate: date | None = None
    birthplace: str | None = None
    gender: str | None = None
    kk_no: str | None = None
    religion: str | None = None
    blood_type: str | None = None
    education: str | None = None
    current_position: str | None = None
    address: str | None = None
    bank_name: str | None = None
    bank_account: str | None = None
    bank_code: str | None = None
    join_date: date | None = None
    status: EmployeeStatus | None = None
    marital_status: MaritalStatus | None = None
    dependents: int | None = None
    base_salary: float | None = Field(None, ge=0)
    jkk_risk_category: int | None = None
    employment_type: EmploymentType | None = None
    # Taut/lepas akun login self-service (role karyawan); null = lepas tautan.
    user_id: UUID | None = None
    # Lokasi kerja untuk geofencing absensi (Fase 34); null = absen bebas.
    site_id: UUID | None = None
    # Shift default tetap (Fase 36); null = shift belum diatur.
    shift_start_time: time | None = None
    shift_end_time: time | None = None
    bpjs_kesehatan_status: str | None = None
    bpjs_ketenagakerjaan_status: str | None = None
    bpjs_kesehatan_valid_until: date | None = None
    bpjs_ketenagakerjaan_valid_until: date | None = None
    grade: str | None = None
    level: str | None = None
    division: str | None = None
    position: str | None = None
    citizen_address: dict | None = None
    residential_address: dict | None = None


class EmployeeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    employee_no: str
    full_name: str
    placement_id: UUID | None
    ktp_no: str | None
    npwp_no: str | None
    bpjs_kesehatan_no: str | None
    bpjs_ketenagakerjaan_no: str | None
    phone: str | None
    email: str | None = None
    birthdate: date | None = None
    birthplace: str | None = None
    gender: str | None = None
    kk_no: str | None = None
    religion: str | None = None
    blood_type: str | None = None
    education: str | None = None
    current_position: str | None = None
    address: str | None
    bank_name: str | None
    bank_account: str | None
    bank_code: str | None = None
    bank_account_verified: bool = False
    bank_account_verified_name: str | None = None
    bank_account_verified_at: datetime | None = None
    join_date: date | None
    marital_status: MaritalStatus | None
    dependents: int
    base_salary: float
    jkk_risk_category: int | None
    employment_type: EmploymentType
    user_id: UUID | None
    status: EmployeeStatus
    bpjs_kesehatan_status: str | None = None
    bpjs_ketenagakerjaan_status: str | None = None
    bpjs_kesehatan_valid_until: date | None = None
    bpjs_ketenagakerjaan_valid_until: date | None = None
    bpjs_kesehatan_card_key: str | None = None
    bpjs_ketenagakerjaan_card_key: str | None = None
    grade: str | None = None
    level: str | None = None
    division: str | None = None
    position: str | None = None
    citizen_address: dict = {}
    residential_address: dict = {}
    payroll_locked: bool = False
    payroll_locked_at: datetime | None = None
    referral_code: str | None = None
    site_id: UUID | None = None
    shift_start_time: time | None = None
    shift_end_time: time | None = None
    # Klien & job order asal (lewat `placement_id`) -- read-only, dibaca dari
    # properti model (`hrd/models.py::Employee.placement_client_*`), TIDAK
    # ada di Create/Update (immutable, cuma keisi lewat `/employees/onboard`).
    placement_client_id: UUID | None = None
    placement_client_name: str | None = None
    placement_job_order_id: UUID | None = None
    placement_job_title: str | None = None
    created_at: datetime
    updated_at: datetime

    @computed_field  # type: ignore[prop-decorator]
    @property
    def ptkp_label(self) -> str | None:
        """Label PTKP (mis. "K/1") dari status kawin+tanggungan -- dihitung
        di sini (bukan disimpan), reuse rumus kategori `payroll/tax.py`
        supaya satu sumber kebenaran dgn perhitungan pajak sesungguhnya."""
        if self.marital_status is None:
            return None
        from app.modules.payroll.tax import TaxProfile

        key = TaxProfile(
            marital_status=self.marital_status.value, dependents=self.dependents
        ).ptkp_key
        status, deps = key.split("_")
        return f"{status.upper()}/{deps}"


class BankOptionOut(BaseModel):
    """Satu bank dari daftar provider validasi rekening (`GET /employees/bank-options`)."""

    code: str
    name: str


class EmergencyContactCreate(BaseModel):
    name: str
    relation: str | None = None
    phone: str | None = None
    is_primary: bool = False


class EmergencyContactUpdate(BaseModel):
    name: str | None = None
    relation: str | None = None
    phone: str | None = None
    is_primary: bool | None = None


class EmergencyContactOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    employee_id: UUID
    name: str
    relation: str | None
    phone: str | None
    is_primary: bool
    created_at: datetime


class InsuranceCreate(BaseModel):
    provider: str = "lainnya"
    policy_no: str
    status: str = "aktif"
    start_date: date | None = None
    valid_until: date | None = None


class InsuranceUpdate(BaseModel):
    provider: str | None = None
    policy_no: str | None = None
    status: str | None = None
    start_date: date | None = None
    valid_until: date | None = None


class InsuranceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    employee_id: UUID
    provider: str
    policy_no: str
    status: str
    start_date: date | None
    valid_until: date | None
    card_object_key: str | None
    policy_object_key: str | None
    uploaded_by: UUID | None
    uploaded_at: datetime
    created_at: datetime


class OnboardCreate(_IdentityFields):
    """Data minimum saat mengangkat kandidat yang sudah diterima klien."""

    placement_id: UUID
    employee_no: str | None = None
    join_date: date | None = None
    phone: str | None = None


class OnboardingInviteCreate(BaseModel):
    placement_id: UUID
    days: int = 14
    document_types: list[HrDocumentType] | None = None


class OnboardingSubmitIn(_IdentityFields):
    """Subset field Employee yang boleh diisi kandidat sendiri lewat link
    self-service -- SENGAJA TIDAK termasuk employee_no/base_salary/grade/
    level/employment_type/join_date (ranah HR/perusahaan, bukan data
    pribadi kandidat)."""

    phone: str | None = None
    ktp_no: str | None = None
    npwp_no: str | None = None
    bpjs_kesehatan_no: str | None = None
    bpjs_ketenagakerjaan_no: str | None = None
    bank_name: str | None = None
    bank_account: str | None = None
    marital_status: MaritalStatus | None = None
    dependents: int = 0
    emergency_contact_name: str | None = None
    emergency_contact_relation: str | None = None
    emergency_contact_phone: str | None = None
    citizen_address: dict = {}
    residential_address: dict = {}
    consent: bool


class OnboardingInviteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    placement_id: UUID
    status: OnboardingInviteStatus
    consent: bool
    requested_document_types: list[str]
    submitted_at: datetime | None
    expires_at: datetime
    applied_at: datetime | None
    created_at: datetime


class OnboardingDocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    document_type: HrDocumentType
    file_name: str
    mime_type: str
    file_size: int
    uploaded_at: datetime


class ContractCreate(BaseModel):
    contract_no: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    notes: str | None = None
    contract_type: ContractType | None = None
    # Diisi via POST /contracts/{id}/extend (lihat router) -- bukan
    # diketik manual lewat form Tambah Kontrak biasa.
    previous_contract_id: UUID | None = None


class ContractUpdate(BaseModel):
    contract_no: str | None = None
    start_date: date | None = None
    end_date: date | None = None
    notes: str | None = None
    sign_status: ContractSignStatus | None = None
    contract_type: ContractType | None = None


class ContractOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    employee_id: UUID
    contract_no: str
    start_date: date | None
    end_date: date | None
    sign_status: ContractSignStatus
    signed_at: datetime | None
    file_name: str | None
    mime_type: str | None
    file_size: int
    notes: str | None
    template_id: UUID | None = None
    previous_contract_id: UUID | None = None
    contract_type: ContractType | None = None
    created_at: datetime


class ContractTemplateFieldDef(BaseModel):
    """Satu baris `field_schema` template kontrak karyawan -- Fase 25.

    `type="list"` (+ `list_style`) BARU dari sini, belum ada di
    `presales.TemplateFieldDef` -- klausul kontrak bernomor/alfabet
    (mis. job description), item bisa tambah/hapus di UI."""

    key: str
    label: str
    type: str = "text"  # text | textarea | number | date | list
    list_style: str = "numeric"  # numeric | alpha -- dipakai kalau type == "list"


class EmploymentContractTemplateCreate(BaseModel):
    name: str
    field_schema: list[ContractTemplateFieldDef]
    footer_text: str | None = None


class EmploymentContractTemplateUpdate(BaseModel):
    name: str | None = None
    field_schema: list[ContractTemplateFieldDef] | None = None
    footer_text: str | None = None
    is_active: bool | None = None


class EmploymentContractTemplateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    field_schema: list[ContractTemplateFieldDef]
    footer_text: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime

    @field_validator("field_schema", mode="before")
    @classmethod
    def _parse_field_schema(cls, v: object) -> object:
        return json.loads(v) if isinstance(v, str) else v


class ContractGenerateDocumentIn(BaseModel):
    template_id: UUID
    field_values: dict = {}


class ContractExpiringOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    contract_id: UUID
    contract_no: str
    employee_id: UUID
    employee_name: str
    employee_no: str
    end_date: date
    days_left: int


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    employee_id: UUID
    document_type: HrDocumentType
    title: str
    version: int
    file_name: str
    mime_type: str
    file_size: int
    notes: str | None
    uploaded_at: datetime


class WarningLetterCreate(BaseModel):
    letter_type: WarningLetterType
    reason: str
    issued_at: date | None = None


class WarningLetterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    employee_id: UUID
    letter_type: WarningLetterType
    reason: str
    issued_at: date
    valid_until: date | None
    is_active: bool
    file_name: str | None
    mime_type: str | None
    file_size: int
    issued_by: UUID | None
    created_at: datetime


class EmployeeMovementCreate(BaseModel):
    movement_type: MovementType
    previous_grade: str | None = None
    new_grade: str | None = None
    previous_level: str | None = None
    new_level: str | None = None
    previous_division: str | None = None
    new_division: str | None = None
    previous_position: str | None = None
    new_position: str | None = None
    effective_date: date
    notes: str | None = None


class EmployeeMovementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    employee_id: UUID
    movement_type: MovementType
    previous_grade: str | None
    new_grade: str | None
    previous_level: str | None
    new_level: str | None
    previous_division: str | None
    new_division: str | None
    previous_position: str | None
    new_position: str | None
    effective_date: date
    notes: str | None
    created_by: UUID | None
    created_at: datetime


class VaccineRecordCreate(BaseModel):
    vaccine_name: str
    dose_number: int = 1
    vaccinated_at: date
    location: str | None = None


class VaccineRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    employee_id: UUID
    vaccine_name: str
    dose_number: int
    vaccinated_at: date
    location: str | None
    created_at: datetime


class SalaryImpactIn(BaseModel):
    """Gaji pokok yang sedang dipertimbangkan (belum disimpan)."""

    base_salary: float = Field(..., ge=0, le=10_000_000_000)
