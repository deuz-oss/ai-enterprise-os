"""Shift kerja, jadwal shift bergilir (roster), dan hitung keterlambatan.

- `Shift`: definisi jam kerja + toleransi terlambat.
- `ShiftAssignment`: shift per karyawan per tanggal. Roster bergilir dibuat
  dari pola berulang, mis. [Pagi, Pagi, Malam, Malam, Libur, Libur].
- `late_minutes_for`: dipakai `ess/service.py::mobile_clock` saat clock-in
  untuk menandai status `terlambat` otomatis.

Urutan sumber jam shift untuk satu karyawan pada satu tanggal:
1. baris `ShiftAssignment` tanggal itu (shift_id kosong = libur, tidak dihitung terlambat);
2. jam shift default karyawan (`employees.shift_start_time`, toleransi 0);
3. tidak ada keduanya = tidak dihitung terlambat (perilaku lama).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import parse_uuid
from app.modules.attendance.models import Shift, ShiftAssignment
from app.modules.hrd.models import Employee

MAX_ROSTER_DAYS = 92  # satu kali generate maksimal ±3 bulan
MAX_PATTERN_LEN = 31


@dataclass(frozen=True)
class EffectiveShift:
    name: str
    start_time: time
    end_time: time
    grace_minutes: int
    source: str  # "jadwal" | "default"


def _tz() -> ZoneInfo:
    return ZoneInfo(get_settings().attendance_timezone)


# ---------- Definisi shift ----------


def list_shifts(db: Session, include_inactive: bool = False) -> list[Shift]:
    stmt = select(Shift).order_by(Shift.start_time, Shift.name)
    if not include_inactive:
        stmt = stmt.where(Shift.is_active.is_(True))
    return list(db.execute(stmt).scalars().all())


def _get_shift(db: Session, shift_id) -> Shift:
    shift = db.get(Shift, parse_uuid(shift_id))
    if shift is None:
        raise HTTPException(status_code=404, detail="Shift tidak ditemukan")
    return shift


def create_shift(db: Session, payload) -> Shift:
    shift = Shift(
        name=payload.name.strip(),
        start_time=payload.start_time,
        end_time=payload.end_time,
        grace_minutes=payload.grace_minutes,
        is_active=True,
    )
    db.add(shift)
    db.commit()
    db.refresh(shift)
    return shift


def update_shift(db: Session, shift_id: str, payload) -> Shift:
    shift = _get_shift(db, shift_id)
    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"] is not None:
        data["name"] = data["name"].strip()
    for field, value in data.items():
        if value is not None:
            setattr(shift, field, value)
    db.commit()
    db.refresh(shift)
    return shift


# ---------- Roster ----------


def _employees(db: Session, employee_ids: list[UUID]) -> list[Employee]:
    if not employee_ids:
        raise HTTPException(status_code=422, detail="Pilih minimal satu karyawan")
    rows = list(db.execute(select(Employee).where(Employee.id.in_(employee_ids))).scalars().all())
    if len(rows) != len(set(employee_ids)):
        raise HTTPException(status_code=404, detail="Sebagian karyawan tidak ditemukan")
    return rows


def generate_roster(db: Session, payload) -> int:
    """Isi jadwal dari pola berulang; menimpa jadwal lama di rentang yang sama.

    `pattern` adalah daftar id shift (atau null = libur) yang diulang mulai
    `start_date` sampai `end_date`. `offsets` opsional per karyawan untuk
    memutar posisi awal pola, supaya tim bergantian (A mulai Pagi, B mulai Malam).
    Mengembalikan jumlah baris jadwal yang ditulis.
    """
    if payload.end_date < payload.start_date:
        raise HTTPException(status_code=422, detail="Tanggal akhir sebelum tanggal mulai")
    days = (payload.end_date - payload.start_date).days + 1
    if days > MAX_ROSTER_DAYS:
        raise HTTPException(
            status_code=422, detail=f"Rentang jadwal maksimal {MAX_ROSTER_DAYS} hari sekali buat"
        )
    if not payload.pattern or len(payload.pattern) > MAX_PATTERN_LEN:
        raise HTTPException(status_code=422, detail=f"Pola shift wajib 1-{MAX_PATTERN_LEN} hari")
    shift_ids = {sid for sid in payload.pattern if sid is not None}
    if shift_ids:
        found = set(
            db.execute(select(Shift.id).where(Shift.id.in_(shift_ids), Shift.is_active.is_(True)))
            .scalars()
            .all()
        )
        if found != shift_ids:
            raise HTTPException(status_code=422, detail="Pola memuat shift yang tidak aktif/ada")

    employees = _employees(db, payload.employee_ids)
    offsets = payload.offsets or {}
    db.execute(
        delete(ShiftAssignment).where(
            ShiftAssignment.employee_id.in_([e.id for e in employees]),
            ShiftAssignment.date >= payload.start_date,
            ShiftAssignment.date <= payload.end_date,
        )
    )
    written = 0
    n = len(payload.pattern)
    for emp in employees:
        offset = int(offsets.get(str(emp.id), 0)) % n
        for i in range(days):
            db.add(
                ShiftAssignment(
                    tenant_id=emp.tenant_id,
                    employee_id=emp.id,
                    date=payload.start_date + timedelta(days=i),
                    shift_id=payload.pattern[(i + offset) % n],
                )
            )
            written += 1
    db.commit()
    return written


def list_roster(
    db: Session,
    start_date: date,
    end_date: date,
    employee_id: str | None = None,
) -> list[ShiftAssignment]:
    if end_date < start_date or (end_date - start_date).days + 1 > MAX_ROSTER_DAYS:
        raise HTTPException(
            status_code=422, detail=f"Rentang tampilan jadwal 1-{MAX_ROSTER_DAYS} hari"
        )
    stmt = (
        select(ShiftAssignment)
        .where(ShiftAssignment.date >= start_date, ShiftAssignment.date <= end_date)
        .order_by(ShiftAssignment.date, ShiftAssignment.employee_id)
    )
    if employee_id:
        stmt = stmt.where(ShiftAssignment.employee_id == parse_uuid(employee_id))
    return list(db.execute(stmt).scalars().all())


def clear_roster(db: Session, employee_id: str, start_date: date, end_date: date) -> int:
    result = db.execute(
        delete(ShiftAssignment).where(
            ShiftAssignment.employee_id == parse_uuid(employee_id),
            ShiftAssignment.date >= start_date,
            ShiftAssignment.date <= end_date,
        )
    )
    db.commit()
    return int(getattr(result, "rowcount", 0) or 0)


# ---------- Hitung keterlambatan ----------


def effective_shift(db: Session, employee: Employee, day: date) -> EffectiveShift | None:
    """Shift yang berlaku untuk karyawan pada satu tanggal (lihat docstring modul)."""
    assignment = db.execute(
        select(ShiftAssignment).where(
            ShiftAssignment.employee_id == employee.id, ShiftAssignment.date == day
        )
    ).scalar_one_or_none()
    if assignment is not None:
        if assignment.shift is None:
            return None  # libur terjadwal
        s = assignment.shift
        return EffectiveShift(s.name, s.start_time, s.end_time, s.grace_minutes, "jadwal")
    start = getattr(employee, "shift_start_time", None)
    end = getattr(employee, "shift_end_time", None)
    if start is None:
        return None
    return EffectiveShift("Default", start, end or start, 0, "default")


def late_minutes_for(shift: EffectiveShift | None, day: date, clock_in: datetime) -> int:
    """Menit terlambat dari jam mulai shift (0 bila dalam toleransi/tanpa shift).

    `clock_in` timezone-aware (UTC); jam shift adalah jam dinding lokal
    `ATTENDANCE_TIMEZONE`. Clock-in sebelum jam mulai = 0.
    """
    if shift is None:
        return 0
    if clock_in.tzinfo is None:
        clock_in = clock_in.replace(tzinfo=UTC)
    start_local = datetime.combine(day, shift.start_time, tzinfo=_tz())
    late = int((clock_in - start_local).total_seconds() // 60)
    if late <= shift.grace_minutes:
        return 0
    return late


def local_date(moment: datetime) -> date:
    """Tanggal kalender lokal (`ATTENDANCE_TIMEZONE`) dari waktu aware."""
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment.astimezone(_tz()).date()


def shift_for_clock_in(
    db: Session, employee: Employee, clock_in: datetime
) -> tuple[EffectiveShift | None, date]:
    """Shift yang relevan untuk satu clock-in, beserta tanggal shift-nya.

    Shift malam yang melewati tengah malam (mis. 23:00-07:00): clock-in pukul
    00:30 dihitung terhadap shift KEMARIN selama masih sebelum jam selesainya.
    Selain itu dipakai shift hari ini (tanggal lokal).
    """
    if clock_in.tzinfo is None:
        clock_in = clock_in.replace(tzinfo=UTC)
    local = clock_in.astimezone(_tz())
    today = local.date()
    yesterday = today - timedelta(days=1)
    prev = effective_shift(db, employee, yesterday)
    if prev is not None and prev.end_time <= prev.start_time and local.time() < prev.end_time:
        return prev, yesterday
    return effective_shift(db, employee, today), today
