from datetime import datetime
from decimal import Decimal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.core.validation import MAX_MONEY, Money, Month, Year
from app.modules.payroll.models import PayrollRunStatus, PayrollRunType, SalaryHoldStatus

# Per slip; menyisakan ruang supaya penjumlahannya tetap muat di Numeric(14, 2).
_MAX = Decimal(str(MAX_MONEY)) // 100


class AttendanceUpsert(BaseModel):
    employee_id: UUID
    year: Year
    month: Month
    present_days: int = Field(default=0, ge=0, le=31)
    overtime_hours: int = Field(default=0, ge=0, le=744)
    notes: str | None = Field(default=None, max_length=500)


class AttendanceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    employee_id: UUID
    year: int
    month: int
    present_days: int
    overtime_hours: int
    client_approved: bool
    approved_at: datetime | None
    notes: str | None


class RunCreate(BaseModel):
    year: Year
    month: Month
    run_type: PayrollRunType = PayrollRunType.internal
    client_id: UUID | None = None

    @model_validator(mode="after")
    def _proyek_needs_client(self) -> "RunCreate":
        if self.run_type == PayrollRunType.proyek and self.client_id is None:
            raise ValueError("Payroll proyek wajib memilih klien")
        if self.run_type == PayrollRunType.internal:
            self.client_id = None
        return self


class GenerateSlipsRequest(BaseModel):
    """Kosong = semua karyawan aktif; isi daftar untuk subset karyawan.

    Fase 9b (opsional, default nonaktif demi kompatibilitas):
    - prorata_absensi: gaji pokok & tunjangan diprorata dari hari hadir
      rekap tervalidasi ÷ hari kerja (Sen–Jum) bulan tersebut.
    - bpjs_enabled: potongan BPJS karyawan + passthrough BPJS perusahaan
      dihitung mesin BPJS dan menjadi line-item Saltab.
    """

    employee_ids: list[UUID] | None = None
    # Decimal: JSON number diparse eksak (tanpa lewat float biner).
    allowance: Decimal = Field(default=Decimal(0), ge=0, le=_MAX)
    deductions: Decimal = Field(default=Decimal(0), ge=0, le=_MAX)
    overtime_rate: Decimal = Field(default=Decimal(0), ge=0, le=_MAX)
    prorata_absensi: bool = False
    bpjs_enabled: bool = False


class PayslipOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    run_id: UUID
    employee_id: UUID
    base_salary: float
    allowance: float
    overtime_hours: int
    overtime_rate: float
    overtime_amount: float
    deductions: float
    gross: float
    pph21_method: str
    tax_pph21: float
    net_pay: float


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    year: int
    month: int
    run_type: PayrollRunType
    client_id: UUID | None
    status: PayrollRunStatus
    finalized_at: datetime | None
    created_at: datetime
    # Jumlah slip di run ini -- UI memakai ini untuk menentukan langkah
    # berikutnya (Generate dulu vs Finalisasi/Kirim ke Klien). Hanya diisi di
    # GET /runs; endpoint lain default 0.
    slip_count: int = 0


class ClientLinkCreate(BaseModel):
    days: int = 14  # masa berlaku token, 1–90 hari


class ClientDecisionIn(BaseModel):
    approved: bool
    name: str = Field(min_length=1, max_length=255)
    note: str | None = None


class TaxPreviewIn(BaseModel):
    gross_monthly: Money
    marital_status: str = "tk"
    dependents: int = Field(default=0, ge=0, le=20)
    method: str = "ter"  # "ter" atau "pasal17"
    months: int = Field(default=1, ge=1, le=12)


# ---------- Saltab ----------


class SaltabComponentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    ctype: str
    code: str
    name: str
    amount: float
    source: str
    notes: str | None


class SaltabRowOut(BaseModel):
    payslip_id: UUID
    employee_name: str
    status_run: str
    components: list[SaltabComponentOut]
    total_earnings: float
    total_deductions: float
    total_passthrough: float


class SaltabComponentUpdate(BaseModel):
    amount: Decimal = Field(le=_MAX)

    @field_validator("amount")
    @classmethod
    def _non_negative(cls, v: Decimal) -> Decimal:
        if v < 0:
            raise ValueError("Nominal komponen tidak boleh negatif")
        return v


class SaltabComponentCreate(BaseModel):
    """Tambah komponen baru ke satu slip (Bonus/Insentif/THR/Kompensasi UUCK/
    Reimbursement/Perdin/Kasbon/dll) — beda dari override yang cuma
    mengubah komponen yang sudah ada."""

    ctype: str
    code: str = Field(min_length=1, max_length=50)
    name: str = Field(min_length=1, max_length=255)
    amount: Decimal = Field(le=_MAX)

    @field_validator("amount")
    @classmethod
    def _non_negative(cls, v: Decimal) -> Decimal:
        if v < 0:
            raise ValueError("Nominal komponen tidak boleh negatif")
        return v

    @field_validator("ctype")
    @classmethod
    def _valid_ctype(cls, v: str) -> str:
        if v not in ("earnings", "deduction"):
            raise ValueError("Jenis komponen harus earnings atau deduction")
        return v


# ---------- Tahan Gaji -> Cairkan ----------


class SendSaltabIn(BaseModel):
    recipient_email: EmailStr


class SalaryHoldCreate(BaseModel):
    amount: Decimal = Field(gt=0, le=_MAX)
    reason: str = Field(min_length=1, max_length=500)


class SalaryHoldOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    employee_id: UUID
    held_payslip_id: UUID
    released_payslip_id: UUID | None
    amount: float
    reason: str
    status: SalaryHoldStatus
    held_at: datetime
    released_at: datetime | None


class EmployeePayslipOut(BaseModel):
    """Riwayat slip gaji satu karyawan lintas periode untuk tab Payroll di
    halaman detail karyawan -- beda dari `MyPayslipOut` (ess) karena tidak
    difilter status final saja dan menyertakan `run_id`."""

    id: str
    run_id: str
    run_status: str
    year: int
    month: int
    base_salary: float
    gross: float
    tax_pph21: float
    net_pay: float


# ---------- Tinjauan sebelum finalisasi (Phase 6 audit) ----------


class ReviewFinding(BaseModel):
    severity: str  # high | medium | info
    kind: str
    employee_id: str | None
    employee_name: str | None
    message: str


class ReviewTotal(BaseModel):
    current: float
    previous: float | None


class ReviewPeriodRef(BaseModel):
    run_id: str
    period: str


class RunReviewOut(BaseModel):
    run_id: str
    period: str
    compared_to: ReviewPeriodRef | None
    totals: dict[str, ReviewTotal]
    findings: list[ReviewFinding]
    findings_total: int
    # Ringkasan AI opsional atas temuan di atas; None bila AI tidak aktif.
    summary: str | None
    summary_source: str  # ai | none
