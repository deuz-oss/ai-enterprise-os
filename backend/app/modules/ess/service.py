import io
from datetime import UTC, date, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core import storage
from app.core.database import parse_uuid
from app.core.export_safe import safe_csv_writer
from app.modules import audit
from app.modules.auth.models import User, UserRole
from app.modules.ess.models import (
    AttendanceCorrection,
    LeaveBalance,
    LeaveRequest,
    LeaveStatus,
    LeaveType,
    OvertimeRequest,
)
from app.modules.ess.schemas import (
    AttendanceCorrectionCreate,
    LeaveBalanceUpsertIn,
    LeaveCreate,
    OvertimeRequestCreate,
)
from app.modules.hrd.models import Employee, EmployeeDocument, EmploymentContract
from app.modules.payroll.models import (
    AttendanceSummary,
    PayrollRun,
    PayrollRunStatus,
    Payslip,
)

_LEAVE_LABELS = {
    "cuti_tahunan": "Cuti Tahunan",
    "izin": "Izin",
    "sakit": "Sakit",
    "cuti_tak_berbayar": "Cuti Tak Berbayar",
}
_BULAN_SINGKAT = [
    "Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des",
]  # fmt: skip


def _fmt_tanggal(d: date) -> str:
    return f"{d.day} {_BULAN_SINGKAT[d.month - 1]} {d.year}"


def _leave_summary(leave) -> str:
    """Teks cuti siap baca untuk notifikasi: "Cuti Tahunan 14 Des 2026 s.d. 15 Des 2026"."""
    label = _LEAVE_LABELS.get(leave.leave_type.value, leave.leave_type.value)
    if leave.start_date == leave.end_date:
        return f"{label} {_fmt_tanggal(leave.start_date)}"
    return f"{label} {_fmt_tanggal(leave.start_date)} s.d. {_fmt_tanggal(leave.end_date)}"


def get_own_employee(db: Session, user) -> Employee:
    """Satu-satunya pintu data portal: karyawan tertaut ke akun login sendiri."""
    employee = db.execute(select(Employee).where(Employee.user_id == user.id)).scalar_one_or_none()
    if employee is None:
        raise HTTPException(
            status_code=404,
            detail="Akun ini belum tertaut ke data karyawan; hubungi HR",
        )
    return employee


# ---------- Mobile GPS+selfie clock in/out (Fase 8 lanjutan) ----------

_ALLOWED_SELFIE_MIME = ("image/jpeg", "image/png")
_MAX_SELFIE_BYTES = 5 * 1024 * 1024


def _valid_coord(lat_raw, long_raw) -> tuple[float, float]:
    try:
        lat, lng = float(lat_raw), float(long_raw)
    except (TypeError, ValueError):
        raise HTTPException(status_code=422, detail="Koordinat GPS tidak valid") from None
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise HTTPException(status_code=422, detail="Koordinat GPS di luar jangkauan")
    return round(lat, 6), round(lng, 6)


def _distance_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Haversine -- jarak great-circle dalam meter."""
    from math import atan2, cos, radians, sin, sqrt

    r = 6371000
    p1, p2 = radians(lat1), radians(lat2)
    dp, dl = radians(lat2 - lat1), radians(lng2 - lng1)
    a = sin(dp / 2) ** 2 + cos(p1) * cos(p2) * sin(dl / 2) ** 2
    return r * 2 * atan2(sqrt(a), sqrt(1 - a))


def _enforce_site_radius(db: Session, employee: Employee, lat: float, lng: float) -> None:
    """Geofencing absensi (Fase 34) -- `Employee.site_id` kosong = absen
    bebas (perilaku lama), terisi = wajib dalam radius `ClientSite`
    itu."""
    from app.modules.clients.models import ClientSite

    if employee.site_id is None:
        return
    site = db.get(ClientSite, employee.site_id)
    if site is None:
        # Site sudah dihapus tapi employee.site_id belum dibersihkan --
        # fail-open (tidak nge-block absensi), bukan fail-closed.
        return
    dist = _distance_meters(lat, lng, float(site.latitude), float(site.longitude))
    if dist > site.radius_meters:
        raise HTTPException(
            status_code=422,
            detail=(
                f"Di luar radius lokasi kerja '{site.name}' "
                f"({dist:.0f}m dari titik, maksimal {site.radius_meters}m)"
            ),
        )


def _validate_selfie(data: bytes, mime: str) -> None:
    if mime not in _ALLOWED_SELFIE_MIME:
        raise HTTPException(status_code=422, detail="Selfie harus JPG atau PNG")
    if len(data) == 0:
        raise HTTPException(status_code=422, detail="Selfie kosong")
    if len(data) > _MAX_SELFIE_BYTES:
        raise HTTPException(status_code=422, detail="Selfie maksimal 5 MB")


def _save_selfie(employee: Employee, direction: str, data: bytes, mime: str) -> str:
    _validate_selfie(data, mime)
    key = storage.new_object_key(
        f"attendance/selfies/{employee.id}", f"{direction}-{date.today().isoformat()}.jpg"
    )
    storage.put_object(key, data, mime)
    return key


# ---------- Anti-curang absensi mobile ----------

# Versi teks persetujuan wajah. Naikkan bila teks FACE_CONSENT_TEXT berubah
# supaya bukti persetujuan merujuk teks yang benar-benar disetujui.
FACE_CONSENT_VERSION = "2026-12"
FACE_CONSENT_TEXT = (
    "Saya setuju foto wajah saya diproses sebagai data biometrik untuk memastikan "
    "absensi dilakukan oleh saya sendiri. Data wajah hanya dipakai untuk verifikasi "
    "absensi, disimpan di server milik perusahaan (tidak dikirim ke layanan pihak "
    "ketiga), dan dihapus bila saya menarik persetujuan atau tidak lagi bekerja. "
    "Saya dapat menarik persetujuan kapan saja dari aplikasi; absensi tetap bisa "
    "dilakukan dengan selfie dan GPS biasa."
)


def _travel_anomaly(db: Session, employee: Employee, lat: float, lng: float, now: datetime):
    """Catatan bila jarak dari titik absen terakhir mustahil ditempuh.

    Membandingkan dengan clock-in/clock-out terakhir (3 hari terakhir).
    Perpindahan < 1 km diabaikan supaya loncatan GPS biasa tidak ditandai.
    """
    from datetime import timedelta

    from app.core.config import get_settings
    from app.modules.attendance.models import AttendanceRecord

    rows = (
        db.execute(
            select(AttendanceRecord)
            .where(
                AttendanceRecord.employee_id == employee.id,
                AttendanceRecord.date >= now.date() - timedelta(days=3),
            )
            .order_by(AttendanceRecord.date.desc())
        )
        .scalars()
        .all()
    )
    points: list[tuple[datetime, str]] = []
    for rec in rows:
        if rec.clock_in and rec.clock_in_geo:
            points.append((rec.clock_in, rec.clock_in_geo))
        if rec.clock_out and rec.clock_out_geo:
            points.append((rec.clock_out, rec.clock_out_geo))
    if not points:
        return None
    last_time, last_geo = max(points, key=lambda p: p[0])
    if last_time.tzinfo is None:
        last_time = last_time.replace(tzinfo=UTC)
    try:
        last_lat, last_lng = (float(x) for x in last_geo.split(","))
    except ValueError:
        return None
    dist_km = _distance_meters(lat, lng, last_lat, last_lng) / 1000
    hours = (now - last_time).total_seconds() / 3600
    if dist_km < 1 or hours <= 0:
        return None
    speed = dist_km / hours
    if speed > get_settings().attendance_max_speed_kmh:
        return f"Pindah {dist_km:.0f} km dalam {hours * 60:.0f} menit sejak absen terakhir"
    return None


def _face_check(db: Session, employee: Employee, data: bytes, mime: str):
    """Verifikasi wajah bila fitur aktif dan karyawan sudah mendaftar.

    Kembalikan (skor, catatan). Mode "block" menolak wajah tidak cocok;
    server wajah yang tidak bisa dihubungi tidak pernah memblokir absensi.
    """
    from app.core.config import get_settings
    from app.core.face import FaceServiceError, get_face_provider
    from app.modules.attendance.models import FaceEnrollment

    provider = get_face_provider()
    if provider is None:
        return None, None
    enrolled = db.execute(
        select(FaceEnrollment.id).where(FaceEnrollment.employee_id == employee.id)
    ).scalar_one_or_none()
    if enrolled is None:
        return None, None
    try:
        score = provider.verify(str(employee.id), data, mime)
    except FaceServiceError:
        return None, "Verifikasi wajah gagal (server wajah tidak dapat dihubungi)"
    settings = get_settings()
    if score >= settings.face_match_threshold:
        return score, None
    if settings.face_recognition_mode == "block":
        audit.log_event(
            db,
            action="attendance.face_mismatch_blocked",
            entity_type="employee",
            entity_id=employee.id,
            detail={"score": round(score, 3)},
        )
        raise HTTPException(
            status_code=422,
            detail=(
                "Wajah tidak cocok dengan wajah terdaftar. Ulangi dengan wajah terlihat "
                "jelas dan cahaya cukup, atau hubungi HR."
            ),
        )
    return score, f"Wajah kurang cocok (skor {score:.2f})"


def face_status(db: Session, user) -> dict:
    from app.core.config import get_settings
    from app.modules.attendance.models import FaceEnrollment

    employee = get_own_employee(db, user)
    row = db.execute(
        select(FaceEnrollment).where(FaceEnrollment.employee_id == employee.id)
    ).scalar_one_or_none()
    return {
        "enabled": get_settings().face_recognition_enabled,
        "enrolled": row is not None,
        "consent_at": row.consent_at if row else None,
        "consent_version": row.consent_version if row else None,
        "consent_text": FACE_CONSENT_TEXT,
        "current_consent_version": FACE_CONSENT_VERSION,
    }


def enroll_face(db: Session, user, *, photo_data: bytes, photo_mime: str, consent: bool) -> dict:
    """Daftarkan wajah sendiri; wajib persetujuan eksplisit (UU PDP)."""
    from app.core.face import FaceServiceError, get_face_provider
    from app.modules.attendance.models import FaceEnrollment

    provider = get_face_provider()
    if provider is None:
        raise HTTPException(status_code=409, detail="Pengenalan wajah belum diaktifkan perusahaan")
    if not consent:
        raise HTTPException(
            status_code=422, detail="Pendaftaran wajah butuh persetujuan Anda terlebih dahulu"
        )
    employee = get_own_employee(db, user)
    _validate_selfie(photo_data, photo_mime)
    try:
        provider.enroll(str(employee.id), photo_data, photo_mime)
    except FaceServiceError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from None
    key = storage.new_object_key(f"attendance/faces/{employee.id}", "acuan.jpg")
    storage.put_object(key, photo_data, photo_mime)
    row = db.execute(
        select(FaceEnrollment).where(FaceEnrollment.employee_id == employee.id)
    ).scalar_one_or_none()
    old_key = row.reference_selfie_key if row else None
    if row is None:
        row = FaceEnrollment(tenant_id=employee.tenant_id, employee_id=employee.id)
        db.add(row)
    row.consent_at = datetime.now(UTC)
    row.consent_version = FACE_CONSENT_VERSION
    row.reference_selfie_key = key
    db.commit()
    if old_key:
        try:
            storage.delete_object(old_key)
        except Exception:  # noqa: BLE001 - foto lama best-effort dihapus
            pass
    audit.log_event(
        db,
        action="attendance.face_enrolled",
        entity_type="employee",
        entity_id=employee.id,
        detail={"consent_version": FACE_CONSENT_VERSION},
    )
    return face_status(db, user)


def withdraw_face(db: Session, user) -> dict:
    """Tarik persetujuan: hapus data wajah di server wajah dan foto acuan."""
    from app.core.face import FaceServiceError, get_face_provider
    from app.modules.attendance.models import FaceEnrollment

    employee = get_own_employee(db, user)
    row = db.execute(
        select(FaceEnrollment).where(FaceEnrollment.employee_id == employee.id)
    ).scalar_one_or_none()
    if row is None:
        return face_status(db, user)
    provider = get_face_provider()
    if provider is not None:
        try:
            provider.delete(str(employee.id))
        except FaceServiceError as exc:
            # Jangan anggap terhapus bila data di server wajah masih ada.
            raise HTTPException(status_code=502, detail=str(exc)) from None
    if row.reference_selfie_key:
        try:
            storage.delete_object(row.reference_selfie_key)
        except Exception:  # noqa: BLE001
            pass
    db.delete(row)
    db.commit()
    audit.log_event(
        db,
        action="attendance.face_withdrawn",
        entity_type="employee",
        entity_id=employee.id,
    )
    return face_status(db, user)


def get_today_attendance(db: Session, user):
    """Status absen hari ini (bukan `MyAttendanceOut` yang agregat bulanan) --
    dipakai UI portal supaya tahu kondisi tombol clock-in/out yang benar
    SETELAH reload halaman, bukan cuma langsung sesudah aksi."""
    from app.modules.attendance.models import AttendanceRecord

    employee = get_own_employee(db, user)
    return db.execute(
        select(AttendanceRecord).where(
            AttendanceRecord.employee_id == employee.id,
            AttendanceRecord.date == date.today(),
        )
    ).scalar_one_or_none()


def list_week_attendance(db: Session, user, start_date: date | None = None):
    """7 hari (Senin-Minggu) untuk strip kalender halaman Absensi --
    granularitas harian, beda dari `list_own_attendance` yang agregat
    bulanan. `start_date` boleh tanggal manapun dalam minggu itu, dibulatkan
    ke Senin minggu yang sama; default minggu berjalan kalau tidak dikirim."""
    from datetime import timedelta

    from app.modules.attendance.models import AttendanceRecord
    from app.modules.ess.schemas import MyAttendanceWeekDayOut

    employee = get_own_employee(db, user)
    anchor = start_date or date.today()
    monday = anchor - timedelta(days=anchor.weekday())
    sunday = monday + timedelta(days=6)

    records = {
        r.date: r
        for r in db.execute(
            select(AttendanceRecord).where(
                AttendanceRecord.employee_id == employee.id,
                AttendanceRecord.date >= monday,
                AttendanceRecord.date <= sunday,
            )
        ).scalars()
    }
    return [
        MyAttendanceWeekDayOut(
            date=day,
            status=records[day].status.value if day in records else None,
            clock_in=records[day].clock_in if day in records else None,
            clock_out=records[day].clock_out if day in records else None,
        )
        for day in (monday + timedelta(days=i) for i in range(7))
    ]


def mobile_clock(
    db: Session,
    *,
    user,
    direction: str,
    photo_data: bytes,
    photo_mime: str,
    latitude,
    longitude,
    is_mocked: bool = False,
    accuracy: float | None = None,
):
    """Clock-in/out dari app mobile dengan bukti GPS + selfie.

    - clock-in : buat record hari ini (status hadir, source mobile); 409 bila
      sudah ada record (duplikat ditolak — pakai alur HR/Ops untuk koreksi).
    - clock-out: wajib ada record hari ini tanpa clock_out.
    """
    from app.core.geocoding import reverse_geocode
    from app.modules.attendance.models import AttendanceRecord, AttendanceSource, AttendanceStatus
    from app.modules.attendance.service import recompute_month_summary
    from app.modules.notifications.service import notify

    if direction not in ("in", "out"):
        raise HTTPException(status_code=422, detail="Arah clock harus 'in' atau 'out'")

    from app.core.config import get_settings

    employee = get_own_employee(db, user)
    lat, lng = _valid_coord(latitude, longitude)
    if is_mocked and get_settings().attendance_reject_mock_location:
        audit.log_event(
            db,
            action="attendance.mock_location_blocked",
            entity_type="employee",
            entity_id=employee.id,
            detail={"direction": direction, "geo": f"{lat},{lng}"},
        )
        raise HTTPException(
            status_code=422,
            detail=(
                "Lokasi palsu terdeteksi. Matikan aplikasi pengubah lokasi (fake GPS) "
                "dan opsi lokasi tiruan di HP, lalu coba lagi."
            ),
        )
    _enforce_site_radius(db, employee, lat, lng)
    _validate_selfie(photo_data, photo_mime)
    anomalies: list[str] = []
    travel = _travel_anomaly(db, employee, lat, lng, datetime.now(UTC))
    if travel:
        anomalies.append(travel)
    if accuracy is not None and accuracy > 500:
        anomalies.append(f"Akurasi GPS rendah (±{accuracy:.0f} m)")
    face_score, face_note = _face_check(db, employee, photo_data, photo_mime)
    if face_note:
        anomalies.append(face_note)
    selfie_key = _save_selfie(employee, direction, photo_data, photo_mime)
    address = reverse_geocode(lat, lng)

    today = date.today()
    record = db.execute(
        select(AttendanceRecord).where(
            AttendanceRecord.employee_id == employee.id,
            AttendanceRecord.date == today,
        )
    ).scalar_one_or_none()

    now = datetime.now(UTC)
    geo = f"{lat},{lng}"
    if direction == "in":
        if record is not None:
            raise HTTPException(
                status_code=409,
                detail="Absensi hari ini sudah tercatat — ajukan koreksi ke HR/Ops bila keliru",
            )
        # Status non-hadir (cuti/izin/sakit disetujui ESS) tidak boleh ditimpa clock-in.
        # Terlambat otomatis: bandingkan dengan shift berlaku (jadwal bergilir
        # atau jam shift default karyawan) memakai tanggal lokal ATTENDANCE_TIMEZONE;
        # shift malam lewat tengah malam dihitung terhadap shift kemarin.
        from app.modules.attendance.shifts import late_minutes_for, shift_for_clock_in

        shift, shift_day = shift_for_clock_in(db, employee, now)
        late = late_minutes_for(shift, shift_day, now)
        record = AttendanceRecord(
            tenant_id=employee.tenant_id,
            employee_id=employee.id,
            date=today,
            status=AttendanceStatus.terlambat if late > 0 else AttendanceStatus.hadir,
            late_minutes=late,
            clock_in=now,
            clock_in_geo=geo,
            clock_in_address=address,
            clock_in_selfie_key=selfie_key,
            source=AttendanceSource.mobile,
        )
        db.add(record)
        action = "attendance.mobile_clock_in"
        title = f"Clock-in mobile — {employee.full_name}"
    else:
        if record is None:
            raise HTTPException(
                status_code=409, detail="Belum ada clock-in hari ini untuk di-clock-out"
            )
        if record.clock_out is not None:
            raise HTTPException(status_code=409, detail="Clock-out hari ini sudah tercatat")
        record.clock_out = now
        record.clock_out_geo = geo
        record.clock_out_address = address
        record.clock_out_selfie_key = selfie_key
        action = "attendance.mobile_clock_out"
        title = f"Clock-out mobile — {employee.full_name}"

    if anomalies:
        note = "; ".join(f"{'Masuk' if direction == 'in' else 'Pulang'}: {a}" for a in anomalies)
        record.anomaly_note = "; ".join(filter(None, [record.anomaly_note, note]))[:300]
    if face_score is not None:
        record.face_match_score = (
            face_score
            if record.face_match_score is None
            else min(record.face_match_score, face_score)
        )
    db.commit()
    db.refresh(record)
    # Tanpa ini, Rekap Kehadiran (AttendanceSummary, dibaca /me/attendance)
    # tidak pernah ikut ter-update dari clock-in/out mobile -- summary cuma
    # artefak agregasi dari AttendanceRecord, bukan tempat input (lihat
    # docstring model), pola sama `attendance/service.py::upsert_record`.
    recompute_month_summary(db, employee.id, today.year, today.month)
    audit.log_event(
        db,
        action=action,
        entity_type="attendance_record",
        entity_id=record.id,
        object_key=selfie_key,
        detail={
            "geo": geo,
            "employee": str(employee.id),
            **({"anomaly": anomalies} if anomalies else {}),
        },
    )
    # Beri tahu HR & Ops agar anomali (jam aneh, lokasi jauh) cepat terlihat.
    try:
        supervisors = (
            db.execute(
                select(User).where(
                    User.tenant_id == user.tenant_id,
                    User.is_active.is_(True),
                    User.role.in_([UserRole.hr, UserRole.operations]),
                )
            )
            .scalars()
            .all()
        )
        for sup in supervisors:
            notify(
                db,
                user_id=sup.id,
                title=f"Perlu dicek: {title}" if anomalies else title,
                body=f"Pukul {now:%H:%M} · {geo}"
                + (f" · {'; '.join(anomalies)}" if anomalies else ""),
                category="attendance",
                entity_type="attendance_record",
                entity_id=record.id,
            )
    except Exception:  # noqa: BLE001 - notifikasi tidak boleh memblokir absensi
        pass
    return {
        "id": str(record.id),
        "direction": direction,
        "time": now.isoformat(),
        "geo": geo,
        "address": address,
        "status": record.status.value,
        "late_minutes": record.late_minutes or 0,
        "anomaly": "; ".join(anomalies) or None,
        "face_match_score": face_score,
    }


def own_shift_schedule(db: Session, user, start_date: date | None, days: int) -> list[dict]:
    """Jadwal shift sendiri per hari (roster bergilir, jatuh ke jam default)."""
    from datetime import timedelta

    from app.modules.attendance.models import ShiftAssignment
    from app.modules.attendance.shifts import effective_shift

    employee = get_own_employee(db, user)
    start = start_date or date.today()
    days = max(1, min(days, 31))
    end = start + timedelta(days=days - 1)
    libur = {
        a.date
        for a in db.execute(
            select(ShiftAssignment).where(
                ShiftAssignment.employee_id == employee.id,
                ShiftAssignment.date >= start,
                ShiftAssignment.date <= end,
                ShiftAssignment.shift_id.is_(None),
            )
        )
        .scalars()
        .all()
    }
    out: list[dict[str, object]] = []
    for i in range(days):
        day = start + timedelta(days=i)
        shift = effective_shift(db, employee, day)
        if shift is None:
            source = "libur" if day in libur else "kosong"
            out.append(
                {
                    "date": day,
                    "shift_name": None,
                    "start_time": None,
                    "end_time": None,
                    "grace_minutes": 0,
                    "source": source,
                }
            )
        else:
            out.append(
                {
                    "date": day,
                    "shift_name": shift.name,
                    "start_time": shift.start_time,
                    "end_time": shift.end_time,
                    "grace_minutes": shift.grace_minutes,
                    "source": shift.source,
                }
            )
    return out


def own_selfie_url(db: Session, user, record_id: str, which: str) -> str:
    from app.modules.attendance.models import AttendanceRecord

    record = db.get(AttendanceRecord, parse_uuid(record_id))
    if record is None or record.employee.user_id != user.id:
        raise HTTPException(status_code=404, detail="Record absensi tidak ditemukan")
    key = record.clock_in_selfie_key if which == "in" else record.clock_out_selfie_key
    if not key:
        raise HTTPException(status_code=404, detail=f"Tidak ada selfie clock-{which}")
    return storage.presigned_get_url(key)


def list_contracts(db: Session, user) -> list[EmploymentContract]:
    return list(get_own_employee(db, user).contracts)


def list_documents(db: Session, user) -> list[EmployeeDocument]:
    return list(get_own_employee(db, user).documents)


def _get_own_document(db: Session, user, document_id: str) -> EmployeeDocument:
    document = db.get(EmployeeDocument, parse_uuid(document_id))
    if document is None or document.employee.user_id != user.id:
        raise HTTPException(status_code=404, detail="Dokumen tidak ditemukan")
    return document


def _get_own_contract(db: Session, user, contract_id: str) -> EmploymentContract:
    contract = db.get(EmploymentContract, parse_uuid(contract_id))
    if contract is None or contract.employee.user_id != user.id:
        raise HTTPException(status_code=404, detail="Kontrak kerja tidak ditemukan")
    return contract


def document_download_url(db: Session, user, document_id: str) -> str:
    document = _get_own_document(db, user, document_id)
    audit.log_event(
        db,
        action="ess.document.download_url",
        entity_type="employee_document",
        entity_id=document.id,
        object_key=document.object_key,
        detail={"file_name": document.file_name},
    )
    return storage.presigned_get_url(document.object_key)


def contract_file_download_url(db: Session, user, contract_id: str) -> str:
    contract = _get_own_contract(db, user, contract_id)
    if not contract.object_key:
        raise HTTPException(status_code=404, detail="Kontrak belum punya file")
    audit.log_event(
        db,
        action="ess.contract.download_url",
        entity_type="employment_contract",
        entity_id=contract.id,
        object_key=contract.object_key,
        detail={"file_name": contract.file_name},
    )
    return storage.presigned_get_url(contract.object_key)


def list_payslips(db: Session, user) -> list[dict]:
    """Slip gaji sendiri dari payroll run final saja (draft belum boleh terlihat)."""
    own_id = get_own_employee(db, user).id
    rows = db.execute(
        select(Payslip, PayrollRun)
        .join(PayrollRun, Payslip.run_id == PayrollRun.id)
        .where(Payslip.employee_id == own_id)
        .where(PayrollRun.status == PayrollRunStatus.final)
        .order_by(PayrollRun.year.desc(), PayrollRun.month.desc())
    ).all()
    return [
        {
            "id": slip.id,
            "year": run.year,
            "month": run.month,
            "base_salary": slip.base_salary,
            "allowance": slip.allowance,
            "overtime_hours": slip.overtime_hours,
            "overtime_amount": slip.overtime_amount,
            "deductions": slip.deductions,
            "gross": slip.gross,
            "pph21_method": slip.pph21_method,
            "tax_pph21": slip.tax_pph21,
            "net_pay": slip.net_pay,
        }
        for slip, run in rows
    ]


# ---------- Absensi sendiri ----------


def list_own_attendance(
    db: Session, user, year: int | None = None, month: int | None = None
) -> list[AttendanceSummary]:
    """Rekap kehadiran bulanan milik akun sendiri; tanpa parameter = semua periode."""
    stmt = (
        select(AttendanceSummary)
        .where(AttendanceSummary.employee_id == get_own_employee(db, user).id)
        .order_by(AttendanceSummary.year.desc(), AttendanceSummary.month.desc())
    )
    if year is not None:
        stmt = stmt.where(AttendanceSummary.year == year)
    if month is not None:
        stmt = stmt.where(AttendanceSummary.month == month)
    return list(db.execute(stmt).scalars())


# ---------- Pengajuan cuti/izin ----------


def _forbid_self_decision(user, employee) -> None:
    """Pemisahan tugas: HR yang juga karyawan tidak boleh memutus pengajuannya
    sendiri (lembur & koreksi absensi langsung mengalir ke payroll)."""
    if employee is not None and employee.user_id is not None and employee.user_id == user.id:
        raise HTTPException(status_code=403, detail="Tidak bisa memutus pengajuan milik sendiri")


def _get_own_leave(db: Session, user, leave_id: str) -> LeaveRequest:
    leave = db.get(LeaveRequest, parse_uuid(leave_id))
    if leave is None or leave.employee.user_id != user.id:
        raise HTTPException(status_code=404, detail="Pengajuan tidak ditemukan")
    return leave


def create_leave_request(db: Session, user, payload: LeaveCreate) -> LeaveRequest:
    leave = LeaveRequest(
        employee_id=get_own_employee(db, user).id,
        leave_type=payload.leave_type,
        start_date=payload.start_date,
        end_date=payload.end_date,
        reason=(payload.reason or "").strip() or None,
        status=LeaveStatus.pending,
    )
    overlapping = db.execute(
        select(LeaveRequest)
        .where(LeaveRequest.employee_id == leave.employee_id)
        .where(LeaveRequest.status.in_([LeaveStatus.pending, LeaveStatus.approved]))
        .where(LeaveRequest.start_date <= leave.end_date)
        .where(LeaveRequest.end_date >= leave.start_date)
        .limit(1)
    ).scalar_one_or_none()
    if overlapping is not None:
        raise HTTPException(
            status_code=409,
            detail="Sudah ada pengajuan cuti/izin yang bertabrakan pada tanggal tersebut",
        )
    db.add(leave)
    db.commit()
    db.refresh(leave)
    audit.log_event(
        db,
        action="leave.request_submitted",
        entity_type="leave_request",
        entity_id=leave.id,
        detail={
            "leave_type": leave.leave_type.value,
            "start_date": str(leave.start_date),
            "end_date": str(leave.end_date),
        },
    )
    from app.modules.notifications import service as notification_service

    employee = leave.employee
    notification_service.notify_hr_users(
        db,
        title="Pengajuan cuti/izin baru",
        body=(f"{employee.full_name} ({employee.employee_no}) mengajukan {_leave_summary(leave)}"),
        entity_id=leave.id,
    )
    return leave


def list_own_leave_requests(db: Session, user) -> list[LeaveRequest]:
    employee = get_own_employee(db, user)
    return list(
        db.execute(
            select(LeaveRequest)
            .where(LeaveRequest.employee_id == employee.id)
            # Tiebreaker start_date untuk pengajuan dalam detik yang sama.
            .order_by(LeaveRequest.created_at.desc(), LeaveRequest.start_date.desc())
        ).scalars()
    )


def cancel_own_leave_request(db: Session, user, leave_id: str) -> LeaveRequest:
    leave = _get_own_leave(db, user, leave_id)
    if leave.status != LeaveStatus.pending:
        raise HTTPException(
            status_code=409, detail="Hanya pengajuan berstatus menunggu yang bisa dibatalkan"
        )
    leave.status = LeaveStatus.cancelled
    db.commit()
    db.refresh(leave)
    audit.log_event(
        db,
        action="leave.cancelled",
        entity_type="leave_request",
        entity_id=leave.id,
    )
    return leave


# ---------- Pengajuan lembur ----------


def _get_own_overtime(db: Session, user, overtime_id: str) -> OvertimeRequest:
    overtime = db.get(OvertimeRequest, parse_uuid(overtime_id))
    if overtime is None or overtime.employee.user_id != user.id:
        raise HTTPException(status_code=404, detail="Pengajuan lembur tidak ditemukan")
    return overtime


def create_overtime_request(db: Session, user, payload: OvertimeRequestCreate) -> OvertimeRequest:
    overtime = OvertimeRequest(
        employee_id=get_own_employee(db, user).id,
        date=payload.date,
        requested_hours=payload.requested_hours,
        reason=(payload.reason or "").strip() or None,
        status=LeaveStatus.pending,
    )
    db.add(overtime)
    db.commit()
    db.refresh(overtime)
    audit.log_event(
        db,
        action="overtime.requested",
        entity_type="overtime_request",
        entity_id=overtime.id,
        detail={"date": overtime.date.isoformat(), "hours": overtime.requested_hours},
    )
    return overtime


def list_own_overtime_requests(db: Session, user) -> list[OvertimeRequest]:
    employee = get_own_employee(db, user)
    return list(
        db.execute(
            select(OvertimeRequest)
            .where(OvertimeRequest.employee_id == employee.id)
            .order_by(OvertimeRequest.created_at.desc(), OvertimeRequest.date.desc())
        ).scalars()
    )


def cancel_own_overtime_request(db: Session, user, overtime_id: str) -> OvertimeRequest:
    overtime = _get_own_overtime(db, user, overtime_id)
    if overtime.status != LeaveStatus.pending:
        raise HTTPException(
            status_code=409, detail="Hanya pengajuan berstatus menunggu yang bisa dibatalkan"
        )
    overtime.status = LeaveStatus.cancelled
    db.commit()
    db.refresh(overtime)
    audit.log_event(
        db,
        action="overtime.cancelled",
        entity_type="overtime_request",
        entity_id=overtime.id,
    )
    return overtime


# ---------- Lampiran pengajuan (mis. surat dokter) ----------


async def upload_leave_attachment(db: Session, user, leave_id: str, file) -> LeaveRequest:
    """Karyawan melampirkan file pada pengajuannya yang masih menunggu."""
    from app.core import storage

    leave = _get_own_leave(db, user, leave_id)
    if leave.status != LeaveStatus.pending:
        raise HTTPException(
            status_code=409,
            detail="Lampiran hanya untuk pengajuan berstatus menunggu",
        )
    data = await file.read()
    if not data:
        raise HTTPException(status_code=422, detail="File lampiran kosong")
    if len(data) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Ukuran lampiran maksimal 10 MB")
    file_name = file.filename or "lampiran.pdf"
    content_type = file.content_type or "application/octet-stream"
    object_key = storage.new_object_key(f"leave/{leave.employee_id}", file_name)
    storage.put_object(object_key, data, content_type)
    leave.object_key = object_key
    leave.file_name = file_name
    leave.mime_type = content_type
    leave.file_size = len(data)
    db.commit()
    db.refresh(leave)
    audit.log_event(
        db,
        action="leave.attachment_uploaded",
        entity_type="leave_request",
        entity_id=leave.id,
        object_key=object_key,
        detail={"file_name": file_name},
    )
    return leave


def _get_leave_for_download(db: Session, leave_id: str) -> LeaveRequest:
    leave = db.get(LeaveRequest, parse_uuid(leave_id))
    if leave is None:
        raise HTTPException(status_code=404, detail="Pengajuan tidak ditemukan")
    return leave


def own_attachment_download_url(db: Session, user, leave_id: str) -> str:
    from app.core import storage

    leave = _get_own_leave(db, user, leave_id)
    if not leave.object_key:
        raise HTTPException(status_code=404, detail="Pengajuan belum punya lampiran")
    audit.log_event(
        db,
        action="leave.attachment_download_url",
        entity_type="leave_request",
        entity_id=leave.id,
        object_key=leave.object_key,
        detail={"file_name": leave.file_name},
    )
    return storage.presigned_get_url(leave.object_key)


def hr_attachment_download_url(db: Session, leave_id: str) -> str:
    from app.core import storage

    leave = _get_leave_for_download(db, leave_id)
    if not leave.object_key:
        raise HTTPException(status_code=404, detail="Pengajuan belum punya lampiran")
    audit.log_event(
        db,
        action="leave.attachment_download_url",
        entity_type="leave_request",
        entity_id=leave.id,
        object_key=leave.object_key,
        detail={"file_name": leave.file_name},
    )
    return storage.presigned_get_url(leave.object_key)


# ---------- Koreksi absensi oleh karyawan ----------


def _get_own_correction(db: Session, user, correction_id: str) -> AttendanceCorrection:
    correction = db.get(AttendanceCorrection, parse_uuid(correction_id))
    if correction is None or correction.employee.user_id != user.id:
        raise HTTPException(status_code=404, detail="Pengajuan koreksi tidak ditemukan")
    return correction


def create_attendance_correction(
    db: Session, user, payload: AttendanceCorrectionCreate
) -> AttendanceCorrection:
    from app.modules.notifications import service as notification_service

    employee = get_own_employee(db, user)
    duplicate = db.execute(
        select(AttendanceCorrection)
        .where(AttendanceCorrection.employee_id == employee.id)
        .where(AttendanceCorrection.year == payload.year)
        .where(AttendanceCorrection.month == payload.month)
        .where(AttendanceCorrection.status == LeaveStatus.pending)
    ).scalar_one_or_none()
    if duplicate is not None:
        raise HTTPException(
            status_code=409,
            detail=f"Masih ada pengajuan koreksi menunggu untuk periode "
            f"{payload.month}/{payload.year}",
        )
    correction = AttendanceCorrection(
        employee_id=employee.id,
        year=payload.year,
        month=payload.month,
        requested_present_days=payload.requested_present_days,
        requested_overtime_hours=payload.requested_overtime_hours,
        reason=(payload.reason or "").strip() or None,
        status=LeaveStatus.pending,
    )
    db.add(correction)
    db.commit()
    db.refresh(correction)
    audit.log_event(
        db,
        action="attendance_correction.submitted",
        entity_type="attendance_correction",
        entity_id=correction.id,
        detail={
            "period": f"{correction.year}-{correction.month:02d}",
            "present_days": correction.requested_present_days,
            "overtime_hours": correction.requested_overtime_hours,
        },
    )
    notification_service.notify_hr_users(
        db,
        title="Pengajuan koreksi absensi baru",
        body=(
            f"{employee.full_name} mengajukan koreksi absensi "
            f"{correction.month}/{correction.year}: "
            f"{correction.requested_present_days} hari hadir, "
            f"{correction.requested_overtime_hours} jam lembur"
        ),
        entity_id=correction.id,
        entity_type="attendance_correction",
        category="attendance",
    )
    return correction


def list_own_attendance_corrections(db: Session, user) -> list[AttendanceCorrection]:
    own_id = get_own_employee(db, user).id
    return list(
        db.execute(
            select(AttendanceCorrection)
            .where(AttendanceCorrection.employee_id == own_id)
            .order_by(
                AttendanceCorrection.created_at.desc(),
                AttendanceCorrection.year.desc(),
                AttendanceCorrection.month.desc(),
            )
        ).scalars()
    )


def cancel_own_attendance_correction(db: Session, user, correction_id: str) -> AttendanceCorrection:
    correction = _get_own_correction(db, user, correction_id)
    if correction.status != LeaveStatus.pending:
        raise HTTPException(
            status_code=409, detail="Hanya pengajuan berstatus menunggu yang bisa dibatalkan"
        )
    correction.status = LeaveStatus.cancelled
    db.commit()
    db.refresh(correction)
    audit.log_event(
        db,
        action="attendance_correction.cancelled",
        entity_type="attendance_correction",
        entity_id=correction.id,
    )
    return correction


# ---------- Koreksi absensi sisi HR ----------


def hr_list_attendance_corrections(
    db: Session,
    status_filter: LeaveStatus | None = None,
    employee_id=None,
) -> list[AttendanceCorrection]:
    stmt = select(AttendanceCorrection).order_by(
        AttendanceCorrection.created_at.desc(),
        AttendanceCorrection.year.desc(),
        AttendanceCorrection.month.desc(),
    )
    if status_filter is not None:
        stmt = stmt.where(AttendanceCorrection.status == status_filter)
    if employee_id is not None:
        stmt = stmt.where(AttendanceCorrection.employee_id == parse_uuid(str(employee_id)))
    return list(db.execute(stmt).scalars())


def decide_attendance_correction(
    db: Session, user, correction_id: str, approved: bool, note: str | None
) -> AttendanceCorrection:
    """HR memutuskan koreksi; approval menerapkan angka ke rekap absensi."""
    from app.modules.notifications import service as notification_service
    from app.modules.payroll.models import AttendanceSummary

    correction = db.get(AttendanceCorrection, parse_uuid(correction_id))
    if correction is None:
        raise HTTPException(status_code=404, detail="Pengajuan koreksi tidak ditemukan")
    if correction.status != LeaveStatus.pending:
        raise HTTPException(status_code=409, detail="Pengajuan sudah diputus sebelumnya")
    _forbid_self_decision(user, correction.employee)

    if approved:
        summary = db.execute(
            select(AttendanceSummary)
            .where(AttendanceSummary.employee_id == correction.employee_id)
            .where(AttendanceSummary.year == correction.year)
            .where(AttendanceSummary.month == correction.month)
        ).scalar_one_or_none()
        if summary is None:
            summary = AttendanceSummary(
                employee_id=correction.employee_id,
                year=correction.year,
                month=correction.month,
                present_days=correction.requested_present_days,
                overtime_hours=correction.requested_overtime_hours,
                notes=f"Koreksi via portal ({correction.reason or '-'})",
            )
            db.add(summary)
        else:
            summary.present_days = correction.requested_present_days
            summary.overtime_hours = correction.requested_overtime_hours
            # Angka berubah → approval klien di-reset agar diverifikasi ulang.
            summary.client_approved = False
            summary.approved_at = None

    correction.status = LeaveStatus.approved if approved else LeaveStatus.rejected
    correction.decided_by = user.id
    correction.decided_at = datetime.now(UTC)
    correction.decision_note = (note or "").strip() or None
    db.commit()
    db.refresh(correction)
    audit.log_event(
        db,
        action="attendance_correction.decided",
        entity_type="attendance_correction",
        entity_id=correction.id,
        detail={"approved": approved, "status": correction.status.value},
    )
    if correction.employee.user_id is not None:
        keputusan = "disetujui" if approved else "ditolak"
        notification_service.notify(
            db,
            user_id=correction.employee.user_id,
            title=f"Koreksi absensi Anda {keputusan}",
            body=(
                f"Periode {correction.month}/{correction.year}: "
                f"{correction.requested_present_days} hari hadir, "
                f"{correction.requested_overtime_hours} jam lembur"
                + (f" — catatan: {correction.decision_note}" if correction.decision_note else "")
            ),
            category="leave",
            entity_type="attendance_correction",
            entity_id=correction.id,
        )
    return correction


# ---------- Cuti/izin sisi HR ----------


def hr_list_leave_requests(
    db: Session,
    status_filter: LeaveStatus | None = None,
    employee_id=None,
) -> list[LeaveRequest]:
    stmt = select(LeaveRequest).order_by(
        LeaveRequest.created_at.desc(), LeaveRequest.start_date.desc()
    )
    if status_filter is not None:
        stmt = stmt.where(LeaveRequest.status == status_filter)
    if employee_id is not None:
        stmt = stmt.where(LeaveRequest.employee_id == parse_uuid(str(employee_id)))
    return list(db.execute(stmt).scalars())


def decide_leave_request(
    db: Session, user, leave_id: str, approved: bool, note: str | None
) -> LeaveRequest:
    """HR menyetujui/menolak pengajuan yang masih pending.

    Approval cuti tahunan memotong jatah cuti bila kuota untuk tahun
    terkait sudah diatur; tanpa baris balance, approval tidak dibatasi.
    """
    leave = db.get(LeaveRequest, parse_uuid(leave_id))
    if leave is None:
        raise HTTPException(status_code=404, detail="Pengajuan tidak ditemukan")
    if leave.status != LeaveStatus.pending:
        raise HTTPException(status_code=409, detail="Pengajuan sudah diputus sebelumnya")
    _forbid_self_decision(user, leave.employee)
    if approved and leave.leave_type == LeaveType.annual:
        _consume_balance(db, leave)
    leave.status = LeaveStatus.approved if approved else LeaveStatus.rejected
    leave.decided_by = user.id
    leave.decided_at = datetime.now(UTC)
    leave.decision_note = (note or "").strip() or None
    db.commit()
    db.refresh(leave)
    audit.log_event(
        db,
        action="leave.decided",
        entity_type="leave_request",
        entity_id=leave.id,
        detail={"approved": approved, "status": leave.status.value},
    )
    from app.modules.notifications import service as notification_service

    if leave.employee.user_id is not None:
        keputusan = "disetujui" if approved else "ditolak"
        notification_service.notify(
            db,
            user_id=leave.employee.user_id,
            title=f"Pengajuan cuti Anda {keputusan}",
            body=(
                _leave_summary(leave)
                + (f" — catatan: {leave.decision_note}" if leave.decision_note else "")
            ),
            category="leave",
            entity_type="leave_request",
            entity_id=leave.id,
        )
    # Fase 8: cuti/izin yang disetujui otomatis menjadi record absensi harian.
    if approved:
        from app.modules.attendance import service as attendance_service

        attendance_service.sync_leave_records(db, leave)
    return leave


def hr_list_overtime_requests(
    db: Session,
    status_filter: LeaveStatus | None = None,
    employee_id=None,
) -> list[OvertimeRequest]:
    stmt = select(OvertimeRequest).order_by(
        OvertimeRequest.created_at.desc(), OvertimeRequest.date.desc()
    )
    if status_filter is not None:
        stmt = stmt.where(OvertimeRequest.status == status_filter)
    if employee_id is not None:
        stmt = stmt.where(OvertimeRequest.employee_id == parse_uuid(str(employee_id)))
    return list(db.execute(stmt).scalars())


def decide_overtime_request(
    db: Session, user, overtime_id: str, approved: bool, note: str | None
) -> OvertimeRequest:
    """HR menyetujui/menolak pengajuan lembur yang masih pending.

    Disetujui → jam ditambahkan ke `AttendanceRecord.overtime_hours`
    tanggal terkait lewat `attendance.service.sync_overtime_record`,
    sejajar `decide_leave_request` -> `sync_leave_records`.
    """
    overtime = db.get(OvertimeRequest, parse_uuid(overtime_id))
    if overtime is None:
        raise HTTPException(status_code=404, detail="Pengajuan lembur tidak ditemukan")
    if overtime.status != LeaveStatus.pending:
        raise HTTPException(status_code=409, detail="Pengajuan sudah diputus sebelumnya")
    _forbid_self_decision(user, overtime.employee)
    overtime.status = LeaveStatus.approved if approved else LeaveStatus.rejected
    overtime.decided_by = user.id
    overtime.decided_at = datetime.now(UTC)
    overtime.decision_note = (note or "").strip() or None
    db.commit()
    db.refresh(overtime)
    audit.log_event(
        db,
        action="overtime.decided",
        entity_type="overtime_request",
        entity_id=overtime.id,
        detail={"approved": approved, "status": overtime.status.value},
    )
    from app.modules.notifications import service as notification_service

    if overtime.employee.user_id is not None:
        keputusan = "disetujui" if approved else "ditolak"
        notification_service.notify(
            db,
            user_id=overtime.employee.user_id,
            title=f"Pengajuan lembur Anda {keputusan}",
            body=(
                f"{overtime.date} · {overtime.requested_hours} jam"
                + (f" — catatan: {overtime.decision_note}" if overtime.decision_note else "")
            ),
            category="attendance",
            entity_type="overtime_request",
            entity_id=overtime.id,
        )
    if approved:
        from app.modules.attendance import service as attendance_service

        attendance_service.sync_overtime_record(db, overtime)
    return overtime


def _consume_balance(db: Session, leave: LeaveRequest) -> None:
    """Validasi & potong jatah cuti tahunan (dipanggil sebelum status berubah)."""
    days = (leave.end_date - leave.start_date).days + 1
    balance = _balance_for(db, leave.employee_id, leave.start_date.year)
    if balance is None:
        return  # kuota belum diatur HR → tidak dibatasi
    if balance.used_days + days > balance.total_days:
        sisa = balance.total_days - balance.used_days
        raise HTTPException(
            status_code=422,
            detail=(f"Jatah cuti {balance.year} tidak cukup: butuh {days} hari, sisa {sisa} hari"),
        )
    balance.used_days += days


# ---------- Jatah cuti ----------


def _balance_for(db: Session, employee_id, year: int) -> LeaveBalance | None:
    return db.execute(
        select(LeaveBalance)
        .where(LeaveBalance.employee_id == parse_uuid(str(employee_id)))
        .where(LeaveBalance.year == year)
    ).scalar_one_or_none()


def upsert_leave_balance(
    db: Session, employee_id: str, payload: LeaveBalanceUpsertIn
) -> LeaveBalance:
    """HR membuat/memperbarui jatah cuti tahunan; used_days tidak direset."""
    from app.modules.hrd.models import Employee

    employee = db.get(Employee, parse_uuid(employee_id))
    if employee is None:
        raise HTTPException(status_code=404, detail="Karyawan tidak ditemukan")
    balance = _balance_for(db, employee.id, payload.year)
    if balance is None:
        balance = LeaveBalance(
            employee_id=employee.id, year=payload.year, total_days=payload.total_days
        )
        db.add(balance)
    else:
        if payload.total_days < balance.used_days:
            raise HTTPException(
                status_code=422,
                detail=(
                    f"Jatah baru lebih kecil dari yang sudah terpakai ({balance.used_days} hari)"
                ),
            )
        balance.total_days = payload.total_days
    db.commit()
    db.refresh(balance)
    audit.log_event(
        db,
        action="leave.balance_upserted",
        entity_type="leave_balance",
        entity_id=balance.id,
        detail={
            "employee_id": str(employee.id),
            "year": balance.year,
            "total_days": balance.total_days,
        },
    )
    return balance


def get_employee_leave_balance(db: Session, employee_id: str, year: int) -> LeaveBalance | None:
    from app.modules.hrd.models import Employee

    employee = db.get(Employee, parse_uuid(employee_id))
    if employee is None:
        raise HTTPException(status_code=404, detail="Karyawan tidak ditemukan")
    return _balance_for(db, employee.id, year)


def get_own_leave_balance(db: Session, user, year: int | None) -> LeaveBalance | None:
    """Jatah cuti milik akun sendiri; default tahun berjalan. Null = belum diatur."""
    own_id = get_own_employee(db, user).id
    effective_year = year or datetime.now(UTC).year
    return _balance_for(db, own_id, effective_year)


# ---------- Ekspor CSV untuk HR ----------


def leave_recap_csv(db: Session, year: int | None = None) -> tuple[str, str]:
    """CSV seluruh pengajuan cuti/izin dalam satu tahun (semua karyawan)."""
    from app.modules.hrd.models import Employee

    effective_year = year or datetime.now(UTC).year
    rows = db.execute(
        select(LeaveRequest, Employee)
        .join(Employee, LeaveRequest.employee_id == Employee.id)
        .where(LeaveRequest.start_date >= date(effective_year, 1, 1))
        .where(LeaveRequest.start_date <= date(effective_year, 12, 31))
        .order_by(LeaveRequest.start_date, LeaveRequest.created_at)
    ).all()
    buffer = io.StringIO(newline="")
    writer = safe_csv_writer(buffer, delimiter=";")
    writer.writerow(
        [
            "No Induk",
            "Nama Karyawan",
            "Jenis",
            "Mulai",
            "Selesai",
            "Jumlah Hari",
            "Status",
            "Alasan",
            "Catatan Keputusan",
            "Diajukan",
            "Diputuskan",
        ]
    )
    for leave, employee in rows:
        writer.writerow(
            [
                employee.employee_no,
                employee.full_name,
                leave.leave_type.value,
                leave.start_date.isoformat(),
                leave.end_date.isoformat(),
                (leave.end_date - leave.start_date).days + 1,
                leave.status.value,
                leave.reason or "",
                leave.decision_note or "",
                leave.created_at.strftime("%Y-%m-%d %H:%M"),
                leave.decided_at.strftime("%Y-%m-%d %H:%M") if leave.decided_at else "",
            ]
        )
    filename = f"rekap-cuti-{effective_year}.csv"
    return buffer.getvalue(), filename


def attendance_recap_csv(
    db: Session, year: int | None = None, month: int | None = None
) -> tuple[str, str]:
    """CSV rekap kehadiran/lembur; filter tahun & bulan opsional."""
    from app.modules.hrd.models import Employee

    stmt = (
        select(AttendanceSummary, Employee)
        .join(Employee, AttendanceSummary.employee_id == Employee.id)
        .order_by(AttendanceSummary.year, AttendanceSummary.month, Employee.employee_no)
    )
    if year is not None:
        stmt = stmt.where(AttendanceSummary.year == year)
    if month is not None:
        stmt = stmt.where(AttendanceSummary.month == month)
    rows = db.execute(stmt).all()

    buffer = io.StringIO(newline="")
    writer = safe_csv_writer(buffer, delimiter=";")
    writer.writerow(
        [
            "No Induk",
            "Nama Karyawan",
            "Tahun",
            "Bulan",
            "Hari Hadir",
            "Jam Lembur",
            "Approval Klien",
            "Catatan",
        ]
    )
    for summary, employee in rows:
        writer.writerow(
            [
                employee.employee_no,
                employee.full_name,
                summary.year,
                summary.month,
                summary.present_days,
                summary.overtime_hours,
                "ya" if summary.client_approved else "belum",
                summary.notes or "",
            ]
        )
    period = f"{year}" if year is not None else "semua"
    if month is not None:
        period = f"{year}{month:02d}"
    filename = f"rekap-absensi-{period}.csv"
    return buffer.getvalue(), filename


def list_selfservice_accounts(db: Session) -> list[User]:
    """Akun role karyawan bertenanta aktif yang belum tertaut ke karyawan mana pun."""
    from app.core.tenancy import get_tenant

    tenant_id = get_tenant()
    if tenant_id is None:
        return []
    stmt = (
        select(User)
        .outerjoin(Employee, Employee.user_id == User.id)
        .where(User.role == UserRole.employee)
        .where(User.tenant_id == tenant_id)
        .where(User.is_active.is_(True))
        .where(Employee.id.is_(None))
        .order_by(User.email)
    )
    return list(db.execute(stmt).scalars())
