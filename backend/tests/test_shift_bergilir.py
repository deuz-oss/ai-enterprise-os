"""Shift kerja, jadwal shift bergilir (roster), dan terlambat otomatis saat clock-in."""

from datetime import UTC, date, datetime, time, timedelta
from unittest.mock import patch

import pytest
from app.modules.attendance.shifts import EffectiveShift, late_minutes_for

from tests.test_mobile_absensi import _clock, _setup_linked_karyawan


@pytest.fixture(autouse=True)
def _no_real_geocoding():
    with patch("app.core.geocoding.reverse_geocode", return_value=None) as mock:
        yield mock


def _shift(client, admin, name, start, end, grace=0) -> str:
    resp = client.post(
        "/api/v1/attendance/shifts",
        headers=admin,
        json={"name": name, "start_time": start, "end_time": end, "grace_minutes": grace},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


# ---------- Hitung terlambat (unit) ----------


def test_late_minutes_toleransi_dan_zona_waktu():
    pagi = EffectiveShift("Pagi", time(8, 0), time(16, 0), 10, "jadwal")
    day = date(2026, 12, 15)
    # 08:05 WIB = 01:05 UTC → masih dalam toleransi 10 menit
    assert late_minutes_for(pagi, day, datetime(2026, 12, 15, 1, 5, tzinfo=UTC)) == 0
    # 08:25 WIB → terlambat 25 menit (dihitung dari jam mulai, bukan dari akhir toleransi)
    assert late_minutes_for(pagi, day, datetime(2026, 12, 15, 1, 25, tzinfo=UTC)) == 25
    # Datang lebih awal → 0
    assert late_minutes_for(pagi, day, datetime(2026, 12, 15, 0, 30, tzinfo=UTC)) == 0
    # Tanpa shift → tidak pernah terlambat
    assert late_minutes_for(None, day, datetime(2026, 12, 15, 9, 0, tzinfo=UTC)) == 0


def test_shift_malam_lewat_tengah_malam_pakai_shift_kemarin(client):
    from app.modules.attendance.shifts import shift_for_clock_in
    from app.modules.hrd.models import Employee

    admin, _emp, emp_id = _setup_linked_karyawan(client)
    malam = _shift(client, admin, "Malam", "23:00", "07:00", grace=0)
    client.post(
        "/api/v1/attendance/roster/generate",
        headers=admin,
        json={
            "employee_ids": [emp_id],
            "start_date": "2027-02-01",
            "end_date": "2027-02-02",
            "pattern": [malam],
        },
    )
    db = client.testing_session()
    try:
        from uuid import UUID

        employee = db.get(Employee, UUID(emp_id))
        # 00:30 WIB 2 Feb = 17:30 UTC 1 Feb → shift malam 1 Feb, terlambat 90 menit
        moment = datetime(2027, 2, 1, 17, 30, tzinfo=UTC)
        shift, day = shift_for_clock_in(db, employee, moment)
        assert day == date(2027, 2, 1)
        assert late_minutes_for(shift, day, moment) == 90
        # 22:50 WIB 2 Feb → shift malam 2 Feb, belum terlambat
        moment2 = datetime(2027, 2, 2, 15, 50, tzinfo=UTC)
        shift2, day2 = shift_for_clock_in(db, employee, moment2)
        assert day2 == date(2027, 2, 2)
        assert late_minutes_for(shift2, day2, moment2) == 0
    finally:
        db.close()


# ---------- Definisi shift ----------


def test_crud_shift_dan_validasi(client):
    admin, _emp, _emp_id = _setup_linked_karyawan(client)
    malam = _shift(client, admin, "Malam", "23:00", "07:00", grace=15)
    rows = client.get("/api/v1/attendance/shifts", headers=admin).json()
    assert [r["name"] for r in rows] == ["Malam"]
    assert rows[0]["crosses_midnight"] is True

    bad = client.post(
        "/api/v1/attendance/shifts",
        headers=admin,
        json={"name": "X", "start_time": "08:00", "end_time": "16:00", "grace_minutes": -1},
    )
    assert bad.status_code == 422

    off = client.patch(
        f"/api/v1/attendance/shifts/{malam}", headers=admin, json={"is_active": False}
    )
    assert off.status_code == 200
    assert client.get("/api/v1/attendance/shifts", headers=admin).json() == []
    semua = client.get("/api/v1/attendance/shifts?include_inactive=true", headers=admin).json()
    assert len(semua) == 1


def test_karyawan_tidak_boleh_kelola_shift(client):
    _admin, emp, _emp_id = _setup_linked_karyawan(client)
    resp = client.post(
        "/api/v1/attendance/shifts",
        headers=emp,
        json={"name": "Pagi", "start_time": "08:00", "end_time": "16:00"},
    )
    assert resp.status_code == 403


# ---------- Roster bergilir ----------


def test_generate_roster_pola_berulang_dan_offset(client):
    admin, emp, emp_id = _setup_linked_karyawan(client)
    emp2 = client.post(
        "/api/v1/employees", headers=admin, json={"full_name": "Rekan Shift"}
    ).json()["id"]
    pagi = _shift(client, admin, "Pagi", "07:00", "15:00")
    malam = _shift(client, admin, "Malam", "23:00", "07:00")
    start = date(2027, 1, 4)
    end = start + timedelta(days=5)
    resp = client.post(
        "/api/v1/attendance/roster/generate",
        headers=admin,
        json={
            "employee_ids": [emp_id, emp2],
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "pattern": [pagi, pagi, malam, malam, None, None],
            "offsets": {emp2: 2},
        },
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["written"] == 12

    roster = client.get(
        f"/api/v1/attendance/roster?start_date={start}&end_date={end}", headers=admin
    ).json()
    by_emp: dict[str, list] = {}
    for row in roster:
        by_emp.setdefault(row["employee_id"], []).append(row["shift_id"])
    assert by_emp[emp_id] == [pagi, pagi, malam, malam, None, None]
    assert by_emp[emp2] == [malam, malam, None, None, pagi, pagi]

    # Generate ulang menimpa, bukan menggandakan
    again = client.post(
        "/api/v1/attendance/roster/generate",
        headers=admin,
        json={
            "employee_ids": [emp_id],
            "start_date": start.isoformat(),
            "end_date": end.isoformat(),
            "pattern": [malam],
        },
    )
    assert again.json()["written"] == 6
    mine = client.get(
        f"/api/v1/attendance/roster?start_date={start}&end_date={end}&employee_id={emp_id}",
        headers=admin,
    ).json()
    assert [r["shift_id"] for r in mine] == [malam] * 6

    # Karyawan melihat jadwalnya sendiri
    sched = client.get(f"/api/v1/me/shift-schedule?start_date={start}&days=3", headers=emp)
    assert sched.status_code == 200, sched.text
    assert [d["shift_name"] for d in sched.json()] == ["Malam", "Malam", "Malam"]

    cleared = client.delete(
        f"/api/v1/attendance/roster/{emp_id}?start_date={start}&end_date={end}", headers=admin
    )
    assert cleared.json()["deleted"] == 6


def test_generate_roster_validasi(client):
    admin, _emp, emp_id = _setup_linked_karyawan(client)
    pagi = _shift(client, admin, "Pagi", "07:00", "15:00")
    base = {"employee_ids": [emp_id], "pattern": [pagi]}
    terbalik = client.post(
        "/api/v1/attendance/roster/generate",
        headers=admin,
        json={**base, "start_date": "2027-01-10", "end_date": "2027-01-01"},
    )
    assert terbalik.status_code == 422
    kepanjangan = client.post(
        "/api/v1/attendance/roster/generate",
        headers=admin,
        json={**base, "start_date": "2027-01-01", "end_date": "2027-12-31"},
    )
    assert kepanjangan.status_code == 422


# ---------- Terlambat otomatis saat clock-in mobile ----------


def _jam_lokal_sekarang() -> datetime:
    from zoneinfo import ZoneInfo

    return datetime.now(ZoneInfo("Asia/Jakarta"))


def test_clock_in_setelah_toleransi_tercatat_terlambat(client):
    admin, emp, emp_id = _setup_linked_karyawan(client)
    now_local = _jam_lokal_sekarang()
    # Shift mulai 2 jam lalu, toleransi 5 menit → pasti terlambat ±120 menit.
    mulai = (now_local - timedelta(hours=2)).time().replace(second=0, microsecond=0)
    selesai = (now_local + timedelta(hours=6)).time().replace(second=0, microsecond=0)
    sid = _shift(client, admin, "Uji", mulai.strftime("%H:%M"), selesai.strftime("%H:%M"), 5)
    hari = now_local.date()
    # Jadwal kemarin + hari ini: bila jam uji melewati tengah malam, shift ini
    # menjadi shift malam dan clock-in dihitung terhadap shift kemarin.
    gen = client.post(
        "/api/v1/attendance/roster/generate",
        headers=admin,
        json={
            "employee_ids": [emp_id],
            "start_date": (hari - timedelta(days=1)).isoformat(),
            "end_date": hari.isoformat(),
            "pattern": [sid],
        },
    )
    assert gen.status_code == 200, gen.text

    with patch("app.modules.ess.service.storage.put_object", return_value="key"):
        cin = _clock(client, emp, "in")
    assert cin.status_code == 200, cin.text
    body = cin.json()
    assert body["status"] == "terlambat"
    assert 115 <= body["late_minutes"] <= 125

    today = client.get("/api/v1/me/attendance/today", headers=emp).json()
    assert today["status"] == "terlambat"
    assert today["late_minutes"] == body["late_minutes"]


def test_clock_in_tanpa_shift_tetap_hadir(client):
    _admin, emp, _emp_id = _setup_linked_karyawan(client)
    with patch("app.modules.ess.service.storage.put_object", return_value="key"):
        cin = _clock(client, emp, "in")
    assert cin.status_code == 200, cin.text
    assert cin.json()["status"] == "hadir"
    assert cin.json()["late_minutes"] == 0
