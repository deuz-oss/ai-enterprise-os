from fastapi import APIRouter, Depends, File, Form, Query, Response, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.permissions import EMPLOYEES_VIEW_ROLES, HRD_ROLES
from app.core.ratelimit import get_limiter
from app.core.security import get_current_user, require_roles
from app.core.tenancy import get_request_meta
from app.modules.ess import service as ess_service
from app.modules.ess.models import LeaveStatus
from app.modules.ess.schemas import (
    AttendanceCorrectionOut,
    LeaveBalanceOut,
    LeaveBalanceUpsertIn,
    LeaveDecisionIn,
    LeaveOut,
    OvertimeRequestOut,
    SelfserviceAccountOut,
)
from app.modules.hrd import service
from app.modules.hrd.models import EmployeeStatus, HrDocumentType, WarningLetterType
from app.modules.hrd.schemas import (
    BankOptionOut,
    ContractCreate,
    ContractGenerateDocumentIn,
    ContractOut,
    ContractUpdate,
    DocumentOut,
    EmergencyContactCreate,
    EmergencyContactOut,
    EmergencyContactUpdate,
    EmployeeCreate,
    EmployeeMovementCreate,
    EmployeeMovementOut,
    EmployeeOut,
    EmployeeUpdate,
    EmploymentContractTemplateCreate,
    EmploymentContractTemplateOut,
    EmploymentContractTemplateUpdate,
    InsuranceCreate,
    InsuranceOut,
    InsuranceUpdate,
    OnboardCreate,
    OnboardingInviteCreate,
    OnboardingInviteOut,
    OnboardingSubmitIn,
    SalaryImpactIn,
    VaccineRecordCreate,
    VaccineRecordOut,
    WarningLetterOut,
)

router = APIRouter(
    prefix="/employees",
    tags=["hrd"],
    dependencies=[Depends(get_current_user), Depends(require_roles(*HRD_ROLES))],
)

# Router terpisah, khusus dua endpoint "lihat data karyawan": Ops boleh akses
# (dibatasi ke karyawan eksternal, difilter di service.py), tapi TIDAK boleh
# akses endpoint HR administratif lain (leave, insurance, bpjs, kontrak, dst)
# di `router` atas -- makanya perlu router sendiri, bukan cuma tambah role di
# `router` yang otomatis akan membuka semua endpoint HR admin utk Ops (Fase 23).
employees_view_router = APIRouter(
    prefix="/employees",
    tags=["hrd"],
    dependencies=[Depends(get_current_user), Depends(require_roles(*EMPLOYEES_VIEW_ROLES))],
)


@employees_view_router.get("", response_model=list[EmployeeOut])
def list_employees(
    response: Response,
    q: str | None = Query(None, max_length=100),
    status_filter: EmployeeStatus | None = Query(None, alias="status"),
    limit: int = Query(200, ge=1, le=1000),
    offset: int = Query(0, ge=0, le=1_000_000_000),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    rows, total = service.list_employees(
        db,
        q=q,
        status=status_filter,
        limit=limit,
        offset=offset,
        viewer_role=current_user.role.value,
    )
    response.headers["X-Total-Count"] = str(total)
    return rows


@router.post("", response_model=EmployeeOut, status_code=status.HTTP_201_CREATED)
def create_employee(payload: EmployeeCreate, db: Session = Depends(get_db)):
    return service.create_employee(db, payload)


@router.post("/onboard", response_model=EmployeeOut, status_code=201)
def onboard_employee(payload: OnboardCreate, db: Session = Depends(get_db)):
    """Angkat kandidat hasil placement menjadi karyawan aktif."""
    return service.onboard_from_placement(db, payload)


# ---------- Onboarding self-service: link ber-token (statis, sebelum /{employee_id}) ----------


@router.post("/onboarding-invites", status_code=201)
def create_onboarding_invite(
    payload: OnboardingInviteCreate, db: Session = Depends(get_db), user=Depends(get_current_user)
):
    invite, raw = service.create_onboarding_invite(
        db,
        user=user,
        placement_id=str(payload.placement_id),
        days=payload.days,
        document_types=payload.document_types,
    )
    settings = get_settings()
    base = settings.cors_origin_list[0].rstrip("/") if settings.cors_origin_list else ""
    return {
        "invite": OnboardingInviteOut.model_validate(invite),
        "onboarding_url": f"{base}/onboarding/{raw}",
    }


@router.get("/onboarding-invites", response_model=list[OnboardingInviteOut])
def list_onboarding_invites(placement_id: str | None = Query(None), db: Session = Depends(get_db)):
    return service.list_onboarding_invites(db, placement_id=placement_id)


@router.get("/onboarding-invites/{invite_id}")
def get_onboarding_invite(invite_id: str, db: Session = Depends(get_db)):
    detail = service.get_onboarding_invite_detail(db, invite_id)
    return {
        "invite": OnboardingInviteOut.model_validate(detail["invite"]),
        "submitted_data": detail["submitted_data"],
        "documents": detail["documents"],
    }


@router.post("/onboarding-invites/{invite_id}/apply", response_model=EmployeeOut)
def apply_onboarding_invite(
    invite_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)
):
    return service.apply_onboarding_invite(db, user=user, invite_id=invite_id)


@router.post("/onboarding-invites/{invite_id}/revoke", response_model=OnboardingInviteOut)
def revoke_onboarding_invite(
    invite_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)
):
    return service.revoke_onboarding_invite(db, user=user, invite_id=invite_id)


@router.post(
    "/onboarding-invites/{invite_id}/request-resubmission", response_model=OnboardingInviteOut
)
def request_onboarding_resubmission(
    invite_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)
):
    return service.request_onboarding_resubmission(db, user=user, invite_id=invite_id)


# ---------- Portal self-service: akun & cuti (statis, sebelum /{employee_id}) ----------


@router.get("/selfservice-accounts", response_model=list[SelfserviceAccountOut])
def selfservice_accounts(db: Session = Depends(get_db)):
    """Akun role karyawan yang belum tertaut — kandidat untuk diaktifkan."""
    return ess_service.list_selfservice_accounts(db)


@router.get("/bank-options", response_model=list[BankOptionOut])
def list_bank_options():
    """Daftar bank dari provider validasi rekening, utk dropdown pilih bank
    di form edit karyawan. Wajib dideklarasikan sebelum GET /{employee_id}
    (di bawah) supaya "bank-options" tidak ketangkap sbg path-param."""
    return service.list_bank_options()


@router.get("/leave-requests", response_model=list[LeaveOut])
def list_leave_requests(
    status_filter: LeaveStatus | None = Query(None, alias="status"),
    employee_id: str | None = Query(None),
    db: Session = Depends(get_db),
):
    return ess_service.hr_list_leave_requests(
        db, status_filter=status_filter, employee_id=employee_id
    )


@router.get("/reports/leave")
def export_leave_csv(
    year: int | None = Query(None, ge=2000, le=2100), db: Session = Depends(get_db)
):
    """CSV rekap pengajuan cuti/izin satu tahun (default tahun berjalan)."""
    content, filename = ess_service.leave_recap_csv(db, year)
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/reports/attendance")
def export_attendance_csv(
    year: int | None = Query(None, ge=2000, le=2100),
    month: int | None = Query(None, ge=1, le=12),
    db: Session = Depends(get_db),
):
    """CSV rekap kehadiran/lembur; tanpa filter = seluruh periode."""
    content, filename = ess_service.attendance_recap_csv(db, year=year, month=month)
    return Response(
        content=content,
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.patch("/leave-requests/{leave_id}/decision", response_model=LeaveOut)
def decide_leave_request(
    leave_id: str,
    payload: LeaveDecisionIn,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Setujui/tolak pengajuan cuti-izin karyawan (wajib status menunggu)."""
    return ess_service.decide_leave_request(
        db, current_user, leave_id, payload.approved, payload.note
    )


@router.get("/leave-requests/{leave_id}/attachment/download-url")
def leave_attachment_url(leave_id: str, db: Session = Depends(get_db)):
    return {"url": ess_service.hr_attachment_download_url(db, leave_id)}


@router.get("/overtime-requests", response_model=list[OvertimeRequestOut])
def list_overtime_requests(
    status_filter: LeaveStatus | None = Query(None, alias="status"),
    employee_id: str | None = Query(None),
    db: Session = Depends(get_db),
):
    return ess_service.hr_list_overtime_requests(
        db, status_filter=status_filter, employee_id=employee_id
    )


@router.patch("/overtime-requests/{overtime_id}/decision", response_model=OvertimeRequestOut)
def decide_overtime_request(
    overtime_id: str,
    payload: LeaveDecisionIn,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Setujui/tolak pengajuan lembur karyawan (wajib status menunggu)."""
    return ess_service.decide_overtime_request(
        db, current_user, overtime_id, payload.approved, payload.note
    )


@router.get("/attendance-corrections", response_model=list[AttendanceCorrectionOut])
def list_attendance_corrections(
    status_filter: LeaveStatus | None = Query(None, alias="status"),
    employee_id: str | None = Query(None),
    db: Session = Depends(get_db),
):
    """Daftar pengajuan koreksi absensi dari portal karyawan."""
    return ess_service.hr_list_attendance_corrections(
        db, status_filter=status_filter, employee_id=employee_id
    )


@router.patch(
    "/attendance-corrections/{correction_id}/decision",
    response_model=AttendanceCorrectionOut,
)
def decide_attendance_correction(
    correction_id: str,
    payload: LeaveDecisionIn,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    """Setujui (angka diterapkan ke rekap absensi) atau tolak koreksi."""
    return ess_service.decide_attendance_correction(
        db, current_user, correction_id, payload.approved, payload.note
    )


@router.post(
    "/{employee_id}/leave-balance",
    response_model=LeaveBalanceOut,
    status_code=200,
)
def upsert_leave_balance(
    employee_id: str,
    payload: LeaveBalanceUpsertIn,
    db: Session = Depends(get_db),
):
    """Buat/perbarui jatah cuti tahunan karyawan untuk satu periode."""
    return ess_service.upsert_leave_balance(db, employee_id, payload)


@router.get("/{employee_id}/leave-balance", response_model=LeaveBalanceOut | None)
def get_leave_balance(
    employee_id: str,
    year: int = Query(..., ge=2000, le=2100),
    db: Session = Depends(get_db),
):
    """Jatah cuti karyawan untuk satu periode; null bila belum diatur."""
    return ess_service.get_employee_leave_balance(db, employee_id, year)


@router.get("/compliance-digest")
def compliance_digest(db: Session = Depends(get_db)):
    """Digest kepatuhan kontrak & BPJS saat ini (sama dengan isi notifikasi mingguan)."""
    from app.modules.hrd.compliance_digest import build_digest

    return build_digest(db)


@router.get("/contracts/expiring", response_model=list[dict])
def expiring_contracts(within_days: int = Query(30, ge=1, le=365), db: Session = Depends(get_db)):
    return service.expiring_contracts(db, within_days)


@employees_view_router.get("/{employee_id}", response_model=EmployeeOut)
def get_employee(
    employee_id: str, db: Session = Depends(get_db), current_user=Depends(get_current_user)
):
    return service.get_employee(db, employee_id, viewer_role=current_user.role.value)


@router.patch("/{employee_id}", response_model=EmployeeOut)
def update_employee(employee_id: str, payload: EmployeeUpdate, db: Session = Depends(get_db)):
    return service.update_employee(db, employee_id, payload)


@router.post("/{employee_id}/salary-impact")
def salary_impact(employee_id: str, payload: SalaryImpactIn, db: Session = Depends(get_db)):
    """Pratinjau dampak gaji pokok baru ke BPJS, PPh 21, dan take-home
    (audit 2026-11-11 §15 #4). Tidak menyimpan apa pun."""
    from app.modules.payroll.pay_change import salary_change_impact

    employee = service.get_employee(db, employee_id)
    return salary_change_impact(db, employee, payload.base_salary)


@router.delete("/{employee_id}", status_code=204)
def delete_employee(employee_id: str, db: Session = Depends(get_db)):
    service.delete_employee(db, employee_id)


# ---------- Kontrak kerja ----------


@router.post("/{employee_id}/contracts", response_model=ContractOut, status_code=201)
def create_contract(employee_id: str, payload: ContractCreate, db: Session = Depends(get_db)):
    return service.create_contract(db, employee_id, payload)


@router.get("/{employee_id}/contracts", response_model=list[ContractOut])
def list_contracts(employee_id: str, db: Session = Depends(get_db)):
    return service.list_contracts(db, employee_id)


@router.patch("/contracts/{contract_id}", response_model=ContractOut)
def update_contract(contract_id: str, payload: ContractUpdate, db: Session = Depends(get_db)):
    return service.update_contract(db, contract_id, payload)


@router.delete("/contracts/{contract_id}", status_code=204)
def delete_contract(contract_id: str, db: Session = Depends(get_db)):
    service.delete_contract(db, contract_id)


@router.post("/contracts/{contract_id}/extend", response_model=ContractOut, status_code=201)
def extend_contract(contract_id: str, payload: ContractCreate, db: Session = Depends(get_db)):
    """Buat kontrak baru sbg perpanjangan -- riwayat rantai, bukan menimpa."""
    return service.extend_contract(db, contract_id, payload)


@router.post("/contracts/{contract_id}/sign", response_model=ContractOut)
def sign_contract(contract_id: str, db: Session = Depends(get_db)):
    return service.sign_contract(db, contract_id)


@router.post("/contracts/{contract_id}/file", response_model=ContractOut)
async def upload_contract_file(
    contract_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    return await service.upload_contract_file(db, contract_id, file)


@router.get("/contracts/{contract_id}/download-url")
def contract_download_url(contract_id: str, db: Session = Depends(get_db)):
    return {"url": service.contract_file_download_url(db, contract_id)}


# ---------- Template & generate dokumen kontrak (Fase 25) ----------


@router.post(
    "/contract-templates",
    response_model=EmploymentContractTemplateOut,
    status_code=201,
)
def create_contract_template(
    payload: EmploymentContractTemplateCreate, db: Session = Depends(get_db)
):
    return service.create_contract_template(db, payload)


@router.get("/contract-templates", response_model=list[EmploymentContractTemplateOut])
def list_contract_templates(db: Session = Depends(get_db)):
    return service.list_contract_templates(db)


@router.patch("/contract-templates/{template_id}", response_model=EmploymentContractTemplateOut)
def update_contract_template(
    template_id: str, payload: EmploymentContractTemplateUpdate, db: Session = Depends(get_db)
):
    return service.update_contract_template(db, template_id, payload)


@router.post("/contracts/{contract_id}/generate-document", response_model=ContractOut)
def generate_contract_document(
    contract_id: str, payload: ContractGenerateDocumentIn, db: Session = Depends(get_db)
):
    return service.generate_contract_document(
        db, contract_id, str(payload.template_id), payload.field_values
    )


# ---------- Dokumen HR ----------


@router.post("/{employee_id}/documents", response_model=DocumentOut, status_code=201)
async def upload_document(
    employee_id: str,
    file: UploadFile = File(...),
    document_type: HrDocumentType = Form(HrDocumentType.other),
    title: str = Form(""),
    notes: str | None = Form(None),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    return await service.upload_document(
        db, employee_id, document_type, title, file, notes, current_user.id
    )


@router.get("/{employee_id}/documents", response_model=list[DocumentOut])
def list_documents(employee_id: str, db: Session = Depends(get_db)):
    return service.list_documents(db, employee_id)


@router.get("/documents/{document_id}/download-url")
def download_url(document_id: str, db: Session = Depends(get_db)):
    return {"url": service.document_download_url(db, document_id)}


# ---------- Surat Peringatan (SP1/SP2/SP3) — Fase 23 butir 3 ----------


@router.post("/{employee_id}/warning-letters", response_model=WarningLetterOut, status_code=201)
async def create_warning_letter(
    employee_id: str,
    letter_type: WarningLetterType = Form(...),
    reason: str = Form(...),
    issued_at: str | None = Form(None),
    file: UploadFile | None = File(None),
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    from datetime import date

    issued = None
    if issued_at:
        try:
            issued = date.fromisoformat(issued_at)
        except ValueError:
            issued = None
    return await service.create_warning_letter(
        db, employee_id, letter_type, reason, issued, file, current_user.id
    )


@router.get("/{employee_id}/warning-letters", response_model=list[WarningLetterOut])
def list_warning_letters(employee_id: str, db: Session = Depends(get_db)):
    return service.list_warning_letters(db, employee_id)


@router.get("/warning-letters/{letter_id}/download-url")
def warning_letter_download_url(letter_id: str, db: Session = Depends(get_db)):
    return {"url": service.warning_letter_download_url(db, letter_id)}


# ---------- Movements, vaccine records, payroll lock (Fase 26) ----------


@router.post("/{employee_id}/movements", response_model=EmployeeMovementOut, status_code=201)
def create_employee_movement(
    employee_id: str,
    payload: EmployeeMovementCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    return service.create_employee_movement(db, employee_id, payload, current_user.id)


@router.get("/{employee_id}/movements", response_model=list[EmployeeMovementOut])
def list_employee_movements(employee_id: str, db: Session = Depends(get_db)):
    return service.list_employee_movements(db, employee_id)


@router.post("/{employee_id}/vaccine-records", response_model=VaccineRecordOut, status_code=201)
def create_vaccine_record(
    employee_id: str, payload: VaccineRecordCreate, db: Session = Depends(get_db)
):
    return service.create_vaccine_record(db, employee_id, payload)


@router.get("/{employee_id}/vaccine-records", response_model=list[VaccineRecordOut])
def list_vaccine_records(employee_id: str, db: Session = Depends(get_db)):
    return service.list_vaccine_records(db, employee_id)


@router.post("/{employee_id}/payroll-lock", response_model=EmployeeOut)
def lock_employee_payroll(employee_id: str, db: Session = Depends(get_db)):
    return service.set_employee_payroll_lock(db, employee_id, True)


@router.delete("/{employee_id}/payroll-lock", response_model=EmployeeOut)
def unlock_employee_payroll(employee_id: str, db: Session = Depends(get_db)):
    return service.set_employee_payroll_lock(db, employee_id, False)


# ---------- Asuransi one-to-many — PRD v3.0 Workforce ----------


@router.get("/{employee_id}/emergency-contacts", response_model=list[EmergencyContactOut])
def list_emergency_contacts(employee_id: str, db: Session = Depends(get_db)):
    return service.list_emergency_contacts(db, employee_id)


@router.post(
    "/{employee_id}/emergency-contacts", response_model=EmergencyContactOut, status_code=201
)
def create_emergency_contact(
    employee_id: str, payload: EmergencyContactCreate, db: Session = Depends(get_db)
):
    return service.create_emergency_contact(db, employee_id, payload)


@router.patch("/emergency-contacts/{contact_id}", response_model=EmergencyContactOut)
def update_emergency_contact(
    contact_id: str, payload: EmergencyContactUpdate, db: Session = Depends(get_db)
):
    return service.update_emergency_contact(db, contact_id, payload)


@router.delete("/emergency-contacts/{contact_id}", status_code=204)
def delete_emergency_contact(contact_id: str, db: Session = Depends(get_db)):
    service.delete_emergency_contact(db, contact_id)


@router.get("/{employee_id}/insurances", response_model=list[InsuranceOut])
def list_insurances(employee_id: str, db: Session = Depends(get_db)):
    return service.list_insurances(db, employee_id)


@router.post("/{employee_id}/insurances", response_model=InsuranceOut, status_code=201)
def create_insurance(
    employee_id: str,
    payload: InsuranceCreate,
    db: Session = Depends(get_db),
    current_user=Depends(get_current_user),
):
    return service.create_insurance(db, employee_id, payload, uploaded_by=current_user.id)


@router.patch("/insurances/{insurance_id}", response_model=InsuranceOut)
def update_insurance(insurance_id: str, payload: InsuranceUpdate, db: Session = Depends(get_db)):
    return service.update_insurance(db, insurance_id, payload)


@router.delete("/insurances/{insurance_id}", status_code=204)
def delete_insurance(insurance_id: str, db: Session = Depends(get_db)):
    service.delete_insurance(db, insurance_id)


@router.post("/insurances/{insurance_id}/card", response_model=InsuranceOut, status_code=201)
async def upload_insurance_card(
    insurance_id: str, file: UploadFile = File(...), db: Session = Depends(get_db)
):
    return await service.upload_insurance_file(db, insurance_id, file, kind="card")


@router.post("/insurances/{insurance_id}/policy", response_model=InsuranceOut, status_code=201)
async def upload_insurance_policy(
    insurance_id: str, file: UploadFile = File(...), db: Session = Depends(get_db)
):
    return await service.upload_insurance_file(db, insurance_id, file, kind="policy")


@router.get("/insurances/{insurance_id}/card/download-url")
def insurance_card_url(insurance_id: str, db: Session = Depends(get_db)):
    return {"url": service.insurance_file_url(db, insurance_id, kind="card")}


@router.get("/insurances/{insurance_id}/policy/download-url")
def insurance_policy_url(insurance_id: str, db: Session = Depends(get_db)):
    return {"url": service.insurance_file_url(db, insurance_id, kind="policy")}


# ---------- BPJS kartu + valid_until — PRD v3.0 ----------


@router.post("/{employee_id}/bpjs-card", status_code=201)
async def upload_bpjs_card(
    employee_id: str,
    file: UploadFile = File(...),
    bpjs_type: str = Form(...),
    valid_until: str | None = Form(None),
    db: Session = Depends(get_db),
):
    from datetime import date

    vu = None
    if valid_until:
        try:
            vu = date.fromisoformat(valid_until)
        except Exception:
            vu = None
    return await service.upload_bpjs_card(
        db, employee_id, file, bpjs_type=bpjs_type, valid_until=vu
    )


@router.get("/{employee_id}/bpjs-card/{bpjs_type}/download-url")
def bpjs_card_download(employee_id: str, bpjs_type: str, db: Session = Depends(get_db)):
    return {"url": service.bpjs_card_url(db, employee_id, bpjs_type)}


# ---------- Publik (tanpa akun): onboarding self-service via link ber-token ----------
# Guard lisensi/HRD_ROLES TIDAK berlaku di sini -- akses dikontrol token +
# kedaluwarsa, pola sama payroll.router.public_router.

onboarding_public_router = APIRouter(prefix="/onboarding", tags=["onboarding-public"])

_ONBOARDING_RATE_MAX = 30
_ONBOARDING_RATE_WINDOW_SEC = 3600


def _check_onboarding_rate_limit(db: Session) -> None:
    from fastapi import HTTPException

    ip, _ = get_request_meta()
    limiter = get_limiter("onboarding_public_token")
    key = ip or "unknown"
    allowed, retry_after = limiter.check(
        db, key, max_attempts=_ONBOARDING_RATE_MAX, window_seconds=_ONBOARDING_RATE_WINDOW_SEC
    )
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Terlalu banyak percobaan dari lokasi ini. Coba lagi nanti.",
            headers={"Retry-After": str(retry_after)},
        )
    limiter.hit(db, key, window_seconds=_ONBOARDING_RATE_WINDOW_SEC)


@onboarding_public_router.get("/{token}")
def onboarding_public_view(token: str, db: Session = Depends(get_db)):
    _check_onboarding_rate_limit(db)
    return service.onboarding_invite_public_view(db, token)


@onboarding_public_router.post("/{token}")
def onboarding_public_submit(
    token: str, payload: OnboardingSubmitIn, db: Session = Depends(get_db)
):
    _check_onboarding_rate_limit(db)
    return service.submit_onboarding_data(db, token, payload)


@onboarding_public_router.post("/{token}/documents")
async def onboarding_public_upload_document(
    token: str,
    file: UploadFile = File(...),
    document_type: HrDocumentType = Form(...),
    # Izin eksplisit kandidat untuk membaca foto ini dengan AI (UU PDP).
    extract: bool = Form(False),
    db: Session = Depends(get_db),
):
    _check_onboarding_rate_limit(db)
    return await service.upload_onboarding_document(db, token, document_type, file, extract=extract)
