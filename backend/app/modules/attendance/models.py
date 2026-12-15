import enum
from datetime import date, datetime, time
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Integer,
    String,
    Time,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.tenancy import TenantMixin


class AttendanceStatus(str, enum.Enum):
    hadir = "hadir"
    terlambat = "terlambat"
    izin = "izin"
    sakit = "sakit"
    cuti = "cuti"
    alpa = "alpa"
    libur = "libur"
    dinas_luar = "dinas_luar"


class AttendanceSource(str, enum.Enum):
    manual = "manual"
    impor = "impor"
    mobile = "mobile"
    ess = "ess"  # dibuat otomatis dari cuti/izin yang disetujui di ESS


class AttendanceRecord(TenantMixin, Base):
    """Absensi harian satu karyawan (Fase 8).

    Satu baris per karyawan per tanggal. Sumber data: input manual HR/Ops,
    impor CSV mesin fingerprint, mobile GPS+selfie (menyusul), dan otomatis
    dari pengajuan cuti/izin ESS yang disetujui.

    `AttendanceSummary` bulanan adalah artefak agregasi dari tabel ini —
    bukan tempat input.
    """

    __tablename__ = "attendance_records"
    __table_args__ = (UniqueConstraint("employee_id", "date", name="uq_attendance_record_day"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id"), index=True)
    date: Mapped[date] = mapped_column(Date, index=True)
    status: Mapped[AttendanceStatus] = mapped_column(
        Enum(AttendanceStatus, native_enum=False, length=50),
        default=AttendanceStatus.hadir,
        index=True,
    )
    clock_in: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    clock_out: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    # Mobile GPS+selfie (Fase 8 lanjutan): koordinat "lat,long" + objek selfie
    clock_in_geo: Mapped[str | None] = mapped_column(String(60), default=None)
    clock_out_geo: Mapped[str | None] = mapped_column(String(60), default=None)
    # Reverse geocoding (Fase 36) -- resolve SEKALI saat clock-in/out,
    # disimpan permanen (bukan dihitung ulang tiap tampil) supaya catatan
    # historis tidak berubah kalau hasil provider geocoding berubah nanti.
    # Best-effort, null kalau gagal -- tidak pernah memblokir absensi.
    clock_in_address: Mapped[str | None] = mapped_column(String(500), default=None)
    clock_out_address: Mapped[str | None] = mapped_column(String(500), default=None)
    clock_in_selfie_key: Mapped[str | None] = mapped_column(String(500), default=None)
    clock_out_selfie_key: Mapped[str | None] = mapped_column(String(500), default=None)
    overtime_hours: Mapped[int] = mapped_column(Integer, default=0)
    # Menit terlambat dari jam mulai shift (dihitung otomatis saat clock-in
    # mobile/web bila karyawan punya shift hari itu). 0 = tepat waktu / tanpa shift.
    late_minutes: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    source: Mapped[AttendanceSource] = mapped_column(
        Enum(AttendanceSource, native_enum=False, length=50),
        default=AttendanceSource.manual,
    )
    notes: Mapped[str | None] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    employee = relationship("Employee", lazy="selectin")

    @property
    def has_clock_in_selfie(self) -> bool:
        return self.clock_in_selfie_key is not None

    @property
    def has_clock_out_selfie(self) -> bool:
        return self.clock_out_selfie_key is not None


class Shift(TenantMixin, Base):
    """Definisi shift kerja (mis. Pagi 07:00-15:00, Malam 23:00-07:00).

    `grace_minutes` = toleransi: clock-in sampai mulai + toleransi masih
    tercatat hadir; lewat dari itu status menjadi `terlambat`. Shift yang
    melewati tengah malam ditandai otomatis dari end_time < start_time.
    """

    __tablename__ = "shifts"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str] = mapped_column(String(100))
    start_time: Mapped[time] = mapped_column(Time)
    end_time: Mapped[time] = mapped_column(Time)
    grace_minutes: Mapped[int] = mapped_column(Integer, default=0)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    @property
    def crosses_midnight(self) -> bool:
        return self.end_time <= self.start_time


class ShiftAssignment(TenantMixin, Base):
    """Jadwal shift per karyawan per tanggal (roster). Satu baris per hari.

    Shift bergilir dibuat dengan pola berulang (mis. Pagi, Pagi, Malam, Libur)
    lewat `attendance/shifts.py::generate_roster`. `shift_id` kosong = libur.
    Tanpa baris di sini, jam shift default karyawan (`employees.shift_start_time`)
    tetap dipakai -- perilaku lama tidak berubah.
    """

    __tablename__ = "shift_assignments"
    __table_args__ = (UniqueConstraint("employee_id", "date", name="uq_shift_assignment_day"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    employee_id: Mapped[UUID] = mapped_column(ForeignKey("employees.id"), index=True)
    date: Mapped[date] = mapped_column(Date, index=True)
    shift_id: Mapped[UUID | None] = mapped_column(ForeignKey("shifts.id"), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())

    shift = relationship("Shift", lazy="selectin")
