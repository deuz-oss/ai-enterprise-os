"""Audit 2026-11-11 §15 #3: triase impor absensi sebelum diterapkan."""

from tests.conftest import _auth_header
from tests.test_attendance import _employee, _record

HEADER = "employee_no;date;clock_in;clock_out;overtime_hours;status\n"


def _preview(client, headers, csv_text: str):
    return client.post(
        "/api/v1/attendance/import/preview",
        headers=headers,
        files={"file": ("fp.csv", csv_text.encode(), "text/csv")},
    )


def _codes(body: dict, row: int) -> set[str]:
    return {i["code"] for r in body["rows"] if r["row"] == row for i in r["issues"]}


def test_triase_menandai_baris_mencurigakan_tanpa_menulis(client):
    admin = _auth_header(client)
    emp = _employee(client, admin, "Triase Satu")
    no = emp["employee_no"]
    assert _record(client, admin, emp["id"], day="2026-08-03").status_code == 201

    csv_text = HEADER + (
        f"{no};2026-08-03;2026-08-03 08:00;2026-08-03 17:00;0;hadir\n"  # 2: timpa manual
        f"{no};2026-08-04;2026-08-04 17:00;2026-08-04 08:00;0;hadir\n"  # 3: pulang < masuk
        f"{no};2026-08-05;2026-08-05 05:00;2026-08-05 23:30;10;hadir\n"  # 4: > 16 jam, lembur 10
        f"{no};2026-08-06;;;0;hadir\n"  # 5: hadir tanpa jam
        f"{no};2026-08-07;2026-08-07 08:00;;0;sakit\n"  # 6: sakit tapi ada jam
        f"{no};2026-08-08;2026-08-08 08:00;2026-08-08 10:00;3;hadir\n"  # 7: lembur > jam kerja
        f"{no};2026-08-08;2026-08-08 08:00;2026-08-08 17:00;0;hadir\n"  # 8: duplikat
        f"{no};2099-01-01;;;0;libur\n"  # 9: masa depan
        "EMP-HANTU;2026-08-09;;;0;hadir\n"  # 10: tidak ditemukan
        f"{no};2026-08-12;2026-08-12 08:00;2026-08-12 17:00;1;hadir\n"  # 11: bersih
    )
    resp = _preview(client, admin, csv_text)
    assert resp.status_code == 200, resp.text
    body = resp.json()

    assert body["total_rows"] == 10
    assert body["errors"] == 1
    # Baris 2 menimpa record manual; baris 8 menimpa baris 7 di file yang sama.
    assert body["would_update"] == 2
    assert body["would_insert"] == 7
    assert _codes(body, 2) == {"overwrites_existing"}
    assert "clock_out_before_in" in _codes(body, 3)
    assert {"shift_too_long", "overtime_too_high"} <= _codes(body, 4)
    assert _codes(body, 5) == {"present_without_clock"}
    assert _codes(body, 6) == {"absent_with_clock"}
    assert "overtime_exceeds_shift" in _codes(body, 7)
    assert "duplicate_in_file" in _codes(body, 7) and "duplicate_in_file" in _codes(body, 8)
    assert _codes(body, 9) == {"future_date"}
    assert _codes(body, 10) == {"error"}
    assert 11 not in {r["row"] for r in body["rows"]}  # baris bersih tidak dikirim
    assert body["summary_source"] == "none"

    # Pratinjau tidak menulis apa pun.
    records = client.get(
        "/api/v1/attendance/records", headers=admin, params={"year": 2026, "month": 8}
    ).json()
    assert [r["date"] for r in records] == ["2026-08-03"]
    assert records[0]["source"] == "manual"


def test_triase_peringatkan_timpa_absensi_mobile_dan_karyawan_tidak_aktif(client):
    from datetime import date
    from uuid import UUID

    from app.core.tenancy import set_tenant
    from app.modules.attendance.models import AttendanceRecord, AttendanceSource, AttendanceStatus
    from app.modules.hrd.models import Employee

    admin = _auth_header(client)
    emp = _employee(client, admin, "Triase Mobile")
    db = client.testing_session()
    try:
        employee = db.get(Employee, UUID(emp["id"]))
        set_tenant(employee.tenant_id)
        db.add(
            AttendanceRecord(
                employee_id=employee.id,
                date=date(2026, 8, 3),
                status=AttendanceStatus.hadir,
                source=AttendanceSource.mobile,
            )
        )
        employee.join_date = date(2026, 8, 2)
        db.commit()
    finally:
        set_tenant(None)
        db.close()

    no = emp["employee_no"]
    body = _preview(
        client,
        admin,
        HEADER + f"{no};2026-08-03;;;0;alpa\n{no};2026-08-01;;;0;alpa\n",
    ).json()
    assert "overwrites_mobile" in _codes(body, 2)
    assert "before_join" in _codes(body, 3)


def test_impor_duplikat_di_file_tidak_lagi_bentrok(client):
    """Dulu dua baris karyawan+tanggal sama di satu file membuat dua record
    baru (autoflush mati) dan commit gagal di UniqueConstraint."""
    admin = _auth_header(client)
    emp = _employee(client, admin, "Duplikat File")
    no = emp["employee_no"]
    csv_text = HEADER + (
        f"{no};2026-08-10;2026-08-10 08:00;2026-08-10 17:00;0;hadir\n"
        f"{no};2026-08-10;2026-08-10 08:30;2026-08-10 17:30;1;hadir\n"
    )
    resp = client.post(
        "/api/v1/attendance/import",
        headers=admin,
        files={"file": ("fp.csv", csv_text.encode(), "text/csv")},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["inserted"] == 1 and resp.json()["updated"] == 1
    records = client.get(
        "/api/v1/attendance/records", headers=admin, params={"year": 2026, "month": 8}
    ).json()
    assert len(records) == 1 and records[0]["overtime_hours"] == 1
