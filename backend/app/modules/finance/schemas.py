from datetime import date, datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.core.validation import Money, Month, PositiveMoney, Rate, Year
from app.modules.finance.models import CashFlowDirection, InvoiceStatus


class InvoiceGenerateRequest(BaseModel):
    client_id: UUID
    year: Year
    month: Month
    fee_amount: Money = 0
    ppn_rate: Rate | None = None  # None → pakai default konfigurasi
    pph23_rate: Rate | None = None
    notes: str | None = Field(default=None, max_length=500)
    # Payrol proyek dua jalur: tagih dari run tertentu (line-item Saltab)
    run_id: UUID | None = None


class InvoiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    client_id: UUID
    invoice_no: str
    year: int
    month: int
    payroll_total: float
    payroll_run_id: UUID | None = None
    fee_amount: float
    ppn_rate: float
    ppn_amount: float
    pph23_rate: float
    pph23_amount: float
    total_due: float
    status: InvoiceStatus
    issued_date: date | None
    due_date: date | None
    paid_at: datetime | None
    notes: str | None
    tax_invoice_no: str | None = None
    tax_invoice_status: str | None = None
    tax_invoice_date: date | None = None
    lawan_npwp: str | None = None
    lawan_nama: str | None = None
    lawan_alamat: str | None = None
    dpp_amount: float | None = None
    kode_transaksi: str | None = None
    no_seri_faktur: str | None = None
    faktur_pengganti_ref: UUID | None = None
    faktur_status_detail: str | None = None
    efaktur_nsr: str | None = None
    efaktur_qr_url: str | None = None


class TaxInvoiceSet(BaseModel):
    tax_invoice_no: str | None = Field(default=None, max_length=50)
    tax_invoice_date: date | None = None
    lawan_npwp: str | None = Field(default=None, max_length=20)
    lawan_nama: str | None = Field(default=None, max_length=255)
    lawan_alamat: str | None = Field(default=None, max_length=500)
    dpp_amount: Money | None = None
    kode_transaksi: str | None = Field(default=None, max_length=3)
    no_seri_faktur: str | None = Field(default=None, max_length=30)
    tax_invoice_status: str | None = Field(default=None, max_length=30)


class TaxInvoiceReplace(BaseModel):
    pengganti_ref: UUID | None = None


class InvoiceUpdate(BaseModel):
    status: InvoiceStatus | None = None
    due_date: date | None = None
    notes: str | None = Field(default=None, max_length=500)


class AgingRow(BaseModel):
    invoice_id: UUID
    invoice_no: str
    client_name: str
    total_due: float
    due_date: date
    days_overdue: int
    bucket: str


class PaymentRequestCreate(BaseModel):
    pr_type: str = "internal"  # proyek | internal
    # 0/kosong = total neto payroll run.
    amount: Money | None = None
    payroll_run_id: UUID | None = None
    description: str | None = Field(default=None, max_length=500)


class PaymentRequestRejectIn(BaseModel):
    note: str | None = Field(default=None, max_length=500)


class ApprovalStepIn(BaseModel):
    approver_id: UUID | None = None
    approver_role: str | None = None


class ApprovalChainIn(BaseModel):
    steps: list[ApprovalStepIn] | None = None


class CashFlowCreate(BaseModel):
    direction: CashFlowDirection
    category: str = Field(min_length=1, max_length=100)
    amount: PositiveMoney
    entry_date: date | None = None
    description: str | None = Field(default=None, max_length=500)
    invoice_id: UUID | None = None


class CashFlowOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    direction: CashFlowDirection
    category: str
    amount: float
    entry_date: date
    description: str | None
    invoice_id: UUID | None


class CashFlowSummary(BaseModel):
    year: int
    month: int | None
    inflow: float
    outflow: float
    net: float


class ReminderDraftOut(BaseModel):
    """Draf pengingat pembayaran (Phase 6 audit) -- tidak dikirim otomatis."""

    invoice_id: str
    to: str | None
    subject: str
    body: str
    days_overdue: int
    source: str  # ai | template


class ReconFinding(BaseModel):
    severity: str  # high | medium | info
    kind: str
    employee_id: str | None
    employee_name: str | None
    message: str


class ReconTotals(BaseModel):
    headcount_billed: int
    headcount_approved: int
    overtime_billed: int
    overtime_approved: int
    payroll_billed: float
    payroll_current: float | None


class InvoiceReconciliationOut(BaseModel):
    """Rekonsiliasi invoice vs absensi disetujui -- temuan deterministik."""

    invoice_id: str
    invoice_no: str
    period: str
    run_id: str | None
    run_status: str | None
    totals: ReconTotals
    findings: list[ReconFinding]
    findings_total: int
    # Ringkasan AI opsional atas temuan di atas; None bila AI tidak aktif.
    summary: str | None
    summary_source: str  # ai | none
