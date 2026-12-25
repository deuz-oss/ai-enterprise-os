from fastapi import APIRouter, Depends, Query, Response, UploadFile
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.pagination import SEARCH_MAX_LEN, set_total
from app.core.permissions import ATTENDANCE_ROLES, ATTENDANCE_SELFIE_ROLES
from app.core.security import get_current_user, require_roles
from app.modules.attendance import service
from app.modules.attendance.schemas import AttendanceRecordIn, AttendanceRecordOut

ATTENDANCE_MONTH_LIMIT = 20_000

router = APIRouter(
    prefix="/attendance",
    tags=["attendance"],
)


@router.get("/template")
def download_template():
    """Template CSV impor mesin fingerprint (delimiter ;)."""
    return Response(
        content=service.template_csv(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="template-absensi.csv"'},
    )


@router.get("/records", response_model=list[AttendanceRecordOut])
def list_records(
    response: Response,
    year: int = Query(..., ge=2000, le=2100),
    month: int = Query(..., ge=1, le=12),
    employee_id: str | None = Query(None),
    q: str | None = Query(None, max_length=SEARCH_MAX_LEN, description="Nama atau NIK karyawan"),
    # Kalender absensi butuh SEMUA record sebulan dalam satu respons, jadi
    # batasnya jauh di atas list lain (±650 karyawan x 31 hari). Di atas itu
    # frontend memberi peringatan "terpotong" dari X-Total-Count.
    limit: int = Query(ATTENDANCE_MONTH_LIMIT, ge=1, le=ATTENDANCE_MONTH_LIMIT),
    offset: int = Query(0, ge=0, le=1_000_000_000),
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
    _role=Depends(require_roles(*ATTENDANCE_ROLES)),
):
    rows, total = service.list_records_page(
        db,
        year=year,
        month=month,
        employee_id=employee_id,
        q=q,
        limit=limit,
        offset=offset,
    )
    set_total(response, total)
    return rows


@router.post("/records", response_model=AttendanceRecordOut, status_code=201)
def upsert_record(
    payload: AttendanceRecordIn,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
    _role=Depends(require_roles(*ATTENDANCE_ROLES)),
):
    """Input/update manual satu hari; agregasi bulanan dihitung ulang otomatis."""
    record, _inserted = service.upsert_record(db, payload)
    return record


@router.post("/import", response_model=dict)
async def import_csv(
    file: UploadFile,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
    _role=Depends(require_roles(*ATTENDANCE_ROLES)),
):
    """Impor CSV fingerprint; kembalikan jumlah sukses + daftar baris gagal."""
    result = await service.import_csv(db, file)
    return {
        "inserted": result.inserted,
        "updated": result.updated,
        "failed": [f.model_dump() for f in result.failed],
    }


@router.post("/import/preview", response_model=dict)
async def import_preview(
    file: UploadFile,
    db: Session = Depends(get_db),
    _user=Depends(get_current_user),
    _role=Depends(require_roles(*ATTENDANCE_ROLES)),
):
    """Triase CSV sebelum diterapkan: tidak menulis apa pun (audit §15 #3)."""
    from app.core.csv_upload import read_csv_text
    from app.modules.attendance.triage import triage_text

    return triage_text(db, await read_csv_text(file))


@router.post("/summaries/{summary_id}/validate")
def validate_summary(
    summary_id: str,
    lane: str = Query(..., pattern="^(hr|klien)$"),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Validasi dua jalur rekap bulanan: `hr` (internal) atau `klien` (eksternal)."""
    summary = service.validate_summary(db, user, summary_id, lane)
    return {
        "id": str(summary.id),
        "client_approved": summary.client_approved,
        "approved_at": summary.approved_at,
    }


# ---------- Selfie mobile (GPS+selfie) ----------


@router.get("/records/{record_id}/selfie/{which}/download-url")
def selfie_download_url(
    record_id: str,
    which: str,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
    _role=Depends(require_roles(*ATTENDANCE_SELFIE_ROLES)),
):
    """URL unduh selfie absensi — khusus HR/Ops/Management (data pribadi)."""
    from app.core import storage
    from app.core.database import parse_uuid
    from app.modules import audit
    from app.modules.attendance.models import AttendanceRecord

    record = db.get(AttendanceRecord, parse_uuid(record_id))
    if record is None:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail="Record absensi tidak ditemukan")
    key = record.clock_in_selfie_key if which == "in" else record.clock_out_selfie_key
    if not key:
        from fastapi import HTTPException

        raise HTTPException(status_code=404, detail=f"Record ini tidak punya selfie clock-{which}")
    audit.log_event(
        db,
        action="attendance.selfie_viewed",
        entity_type="attendance_record",
        entity_id=record.id,
        object_key=key,
        detail={"which": which, "by": getattr(user, "email", "?")},
    )
    return {"url": storage.presigned_get_url(key)}
