from datetime import date

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_current_user, require_tenant_user
from app.modules.ess import service
from app.modules.ess.schemas import (
    AttendanceCorrectionCreate,
    AttendanceCorrectionOut,
    FaceStatusOut,
    LeaveBalanceOut,
    LeaveCreate,
    LeaveOut,
    MyAttendanceOut,
    MyAttendanceTodayOut,
    MyAttendanceWeekDayOut,
    MyPayslipOut,
    MyShiftDayOut,
    OvertimeRequestCreate,
    OvertimeRequestOut,
    ProfileOut,
)
from app.modules.hrd.schemas import ContractOut, DocumentOut

# Portal "saya": data selalu milik akun yang sedang login (diselesaikan lewat
# Employee.user_id), jadi tidak perlu require_roles — platform_admin diblokir.
router = APIRouter(
    prefix="/me",
    tags=["selfservice"],
    dependencies=[Depends(get_current_user), Depends(require_tenant_user())],
)


@router.get("/profile", response_model=ProfileOut)
def my_profile(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    return service.get_own_employee(db, current_user)


@router.get("/contracts", response_model=list[ContractOut])
def my_contracts(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    return service.list_contracts(db, current_user)


@router.get("/contracts/{contract_id}/download-url")
def my_contract_download_url(
    contract_id: str,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {"url": service.contract_file_download_url(db, current_user, contract_id)}


@router.get("/documents", response_model=list[DocumentOut])
def my_documents(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    return service.list_documents(db, current_user)


@router.get("/documents/{document_id}/download-url")
def my_document_download_url(
    document_id: str,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {"url": service.document_download_url(db, current_user, document_id)}


@router.get("/payslips", response_model=list[MyPayslipOut])
def my_payslips(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    return service.list_payslips(db, current_user)


@router.get("/attendance", response_model=list[MyAttendanceOut])
def my_attendance(
    year: int | None = Query(None),
    month: int | None = Query(None, ge=1, le=12),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return service.list_own_attendance(db, current_user, year=year, month=month)


# ---------- Mobile GPS+selfie clock in/out ----------


@router.get("/attendance/today", response_model=MyAttendanceTodayOut | None)
def my_attendance_today(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    record = service.get_today_attendance(db, current_user)
    return MyAttendanceTodayOut.from_record(record) if record else None


@router.get("/face", response_model=FaceStatusOut)
def my_face_status(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    """Status pendaftaran wajah sendiri + teks persetujuan yang berlaku."""
    return service.face_status(db, current_user)


@router.post("/face", response_model=FaceStatusOut)
async def my_face_enroll(
    file: UploadFile = File(...),
    consent: bool = Form(False),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Daftarkan wajah untuk verifikasi absensi (wajib consent=true)."""
    data = await file.read()
    return service.enroll_face(
        db,
        current_user,
        photo_data=data,
        photo_mime=(file.content_type or "").lower(),
        consent=consent,
    )


@router.delete("/face", response_model=FaceStatusOut)
def my_face_withdraw(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    """Tarik persetujuan dan hapus data wajah sendiri."""
    return service.withdraw_face(db, current_user)


@router.get("/attendance/week", response_model=list[MyAttendanceWeekDayOut])
def my_attendance_week(
    start_date: date | None = Query(None),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return service.list_week_attendance(db, current_user, start_date=start_date)


@router.get("/shift-schedule", response_model=list[MyShiftDayOut])
def my_shift_schedule(
    start_date: date | None = Query(None),
    days: int = Query(14, ge=1, le=31),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Jadwal shift sendiri (default 14 hari ke depan dari hari ini)."""
    return service.own_shift_schedule(db, current_user, start_date, days)


@router.post("/attendance/clock-in")
async def mobile_clock_in(
    file: UploadFile = File(...),
    latitude: float = Form(...),
    longitude: float = Form(...),
    is_mocked: bool = Form(False),
    accuracy: float | None = Form(None),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Clock-in dari app mobile: wajib selfie + koordinat GPS.

    `is_mocked` dan `accuracy` dikirim app dari GPS HP (deteksi lokasi palsu).
    """
    data = await file.read()
    return service.mobile_clock(
        db,
        user=current_user,
        direction="in",
        photo_data=data,
        photo_mime=(file.content_type or "").lower(),
        latitude=latitude,
        longitude=longitude,
        is_mocked=is_mocked,
        accuracy=accuracy,
    )


@router.post("/attendance/clock-out")
async def mobile_clock_out(
    file: UploadFile = File(...),
    latitude: float = Form(...),
    longitude: float = Form(...),
    is_mocked: bool = Form(False),
    accuracy: float | None = Form(None),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Clock-out dari app mobile: wajib selfie + koordinat GPS.

    `is_mocked` dan `accuracy` dikirim app dari GPS HP (deteksi lokasi palsu).
    """
    data = await file.read()
    return service.mobile_clock(
        db,
        user=current_user,
        direction="out",
        photo_data=data,
        photo_mime=(file.content_type or "").lower(),
        latitude=latitude,
        longitude=longitude,
        is_mocked=is_mocked,
        accuracy=accuracy,
    )


@router.get("/attendance/{record_id}/selfie/{which}/download-url")
def my_attendance_selfie_url(
    record_id: str,
    which: str,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Selfie absensi milik sendiri (riwayat portal)."""
    return {"url": service.own_selfie_url(db, current_user, record_id, which)}


# ---------- Pengajuan cuti/izin ----------


@router.get("/leave-requests", response_model=list[LeaveOut])
def my_leave_requests(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    return service.list_own_leave_requests(db, current_user)


@router.post("/leave-requests", response_model=LeaveOut, status_code=201)
def request_leave(
    payload: LeaveCreate,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return service.create_leave_request(db, current_user, payload)


@router.post("/leave-requests/{leave_id}/cancel", response_model=LeaveOut)
def cancel_leave(
    leave_id: str,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return service.cancel_own_leave_request(db, current_user, leave_id)


@router.post("/leave-requests/{leave_id}/attachment", response_model=LeaveOut)
async def upload_leave_attachment(
    leave_id: str,
    file: UploadFile = File(...),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lampirkan file (mis. surat dokter) pada pengajuan yang masih menunggu."""
    return await service.upload_leave_attachment(db, current_user, leave_id, file)


@router.get("/leave-requests/{leave_id}/attachment/download-url")
def my_leave_attachment_url(
    leave_id: str,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return {"url": service.own_attachment_download_url(db, current_user, leave_id)}


@router.get("/overtime-requests", response_model=list[OvertimeRequestOut])
def my_overtime_requests(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    return service.list_own_overtime_requests(db, current_user)


@router.post("/overtime-requests", response_model=OvertimeRequestOut, status_code=201)
def request_overtime(
    payload: OvertimeRequestCreate,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return service.create_overtime_request(db, current_user, payload)


@router.post("/overtime-requests/{overtime_id}/cancel", response_model=OvertimeRequestOut)
def cancel_overtime(
    overtime_id: str,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return service.cancel_own_overtime_request(db, current_user, overtime_id)


@router.get("/leave-balance", response_model=LeaveBalanceOut | None)
def my_leave_balance(
    year: int | None = Query(None),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Sisa jatah cuti tahunan sendiri; null bila HR belum mengatur kuota."""
    return service.get_own_leave_balance(db, current_user, year)


# ---------- Koreksi absensi ----------


@router.get("/attendance-corrections", response_model=list[AttendanceCorrectionOut])
def my_attendance_corrections(
    current_user=Depends(get_current_user), db: Session = Depends(get_db)
):
    return service.list_own_attendance_corrections(db, current_user)


@router.post("/attendance-corrections", response_model=AttendanceCorrectionOut, status_code=201)
def request_attendance_correction(
    payload: AttendanceCorrectionCreate,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Ajukan koreksi angka kehadiran/lembur untuk satu periode."""
    return service.create_attendance_correction(db, current_user, payload)


@router.post(
    "/attendance-corrections/{correction_id}/cancel",
    response_model=AttendanceCorrectionOut,
)
def cancel_attendance_correction(
    correction_id: str,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return service.cancel_own_attendance_correction(db, current_user, correction_id)
