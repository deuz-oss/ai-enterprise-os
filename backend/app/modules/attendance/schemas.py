from datetime import date, datetime, time
from uuid import UUID

from pydantic import BaseModel, ConfigDict, field_validator

from app.modules.attendance.models import AttendanceSource, AttendanceStatus


class AttendanceRecordIn(BaseModel):
    employee_id: UUID
    date: date
    status: AttendanceStatus = AttendanceStatus.hadir
    clock_in: datetime | None = None
    clock_out: datetime | None = None
    overtime_hours: int = 0
    notes: str | None = None

    @field_validator("overtime_hours")
    @classmethod
    def _non_negative(cls, v: int) -> int:
        if v < 0:
            raise ValueError("Jam lembur tidak boleh negatif")
        return v


class AttendanceRecordOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    employee_id: UUID
    date: date
    status: AttendanceStatus
    clock_in: datetime | None
    clock_out: datetime | None
    clock_in_geo: str | None = None
    clock_out_geo: str | None = None
    has_clock_in_selfie: bool = False
    has_clock_out_selfie: bool = False
    overtime_hours: int
    late_minutes: int = 0
    anomaly_note: str | None = None
    face_match_score: float | None = None
    source: AttendanceSource
    notes: str | None


class ImportRowFailure(BaseModel):
    row: int
    employee_no: str
    error: str


class ImportResultOut(BaseModel):
    inserted: int
    updated: int
    failed: list[ImportRowFailure]


# ---------- Shift & jadwal bergilir ----------


class ShiftIn(BaseModel):
    name: str
    start_time: time
    end_time: time
    grace_minutes: int = 0

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        v = v.strip()
        if not v or len(v) > 100:
            raise ValueError("Nama shift wajib diisi (maks 100 karakter)")
        return v

    @field_validator("grace_minutes")
    @classmethod
    def _grace(cls, v: int) -> int:
        if v < 0 or v > 240:
            raise ValueError("Toleransi terlambat 0-240 menit")
        return v


class ShiftUpdate(BaseModel):
    name: str | None = None
    start_time: time | None = None
    end_time: time | None = None
    grace_minutes: int | None = None
    is_active: bool | None = None

    @field_validator("grace_minutes")
    @classmethod
    def _grace(cls, v: int | None) -> int | None:
        if v is not None and (v < 0 or v > 240):
            raise ValueError("Toleransi terlambat 0-240 menit")
        return v


class ShiftOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    start_time: time
    end_time: time
    grace_minutes: int
    is_active: bool
    crosses_midnight: bool


class RosterGenerateIn(BaseModel):
    """Buat jadwal bergilir: `pattern` diulang dari start_date s.d. end_date.

    Isi pattern = id shift, atau null untuk libur. Contoh rotasi 2-2-2:
    [pagi, pagi, malam, malam, null, null]. `offsets` (opsional) memutar posisi
    awal pola per karyawan, mis. {"<id karyawan B>": 2} supaya B mulai di Malam.
    """

    employee_ids: list[UUID]
    start_date: date
    end_date: date
    pattern: list[UUID | None]
    offsets: dict[str, int] | None = None


class ShiftAssignmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    employee_id: UUID
    date: date
    shift_id: UUID | None
