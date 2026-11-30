"""Regresi temuan QA dogfood 2026-11-30 (laporan aeos-dogfood-2026-11-30).

ISSUE-001/002: validasi KTP/NPWP/telepon karyawan (create + update).
ISSUE-007: /overview tidak membocorkan angka CRM/Finance ke role tanpa akses.
ISSUE-008: teks notifikasi cuti terbaca manusia + entity_type yang benar.
ISSUE-011: rentang gaji job order (min <= max), termasuk update parsial.
"""

from tests.conftest import _auth_header
from tests.test_ess import _create_account, _create_karyawan, _link_employee, _submit_leave
from tests.test_recruitment import _client_id, _create_jo

# ---------- ISSUE-001/002: identitas karyawan ----------


def test_create_employee_menolak_ktp_npwp_telepon_tidak_valid(client):
    admin = _auth_header(client)
    for field, value, pesan in [
        ("ktp_no", "123", "No. KTP harus 16 digit angka"),
        ("npwp_no", "xyz", "No. NPWP harus 15 atau 16 digit angka"),
        ("phone", "bukan-nomor", "No. telepon harus berupa angka 8-15 digit"),
    ]:
        resp = client.post(
            "/api/v1/employees", headers=admin, json={"full_name": "Uji Validasi", field: value}
        )
        assert resp.status_code == 422, (field, resp.text)
        assert pesan in resp.text


def test_create_employee_menerima_format_umum_dan_no_induk_sendiri(client):
    admin = _auth_header(client)
    resp = client.post(
        "/api/v1/employees",
        headers=admin,
        json={
            "full_name": "Format Umum",
            "employee_no": "AEO-2026-9001",
            "ktp_no": "3171 0123 4567 8901",
            "npwp_no": "09.123.456.7-890.000",
            "phone": "+62 812-3456-7890",
            "join_date": "2026-11-30",
        },
    )
    assert resp.status_code == 201, resp.text
    body = resp.json()
    assert body["employee_no"] == "AEO-2026-9001"
    assert body["ktp_no"] == "3171 0123 4567 8901"


def test_create_employee_string_kosong_dianggap_tidak_diisi(client):
    admin = _auth_header(client)
    resp = client.post(
        "/api/v1/employees",
        headers=admin,
        json={"full_name": "Kosong", "ktp_no": "", "npwp_no": " ", "phone": ""},
    )
    assert resp.status_code == 201, resp.text
    assert resp.json()["ktp_no"] is None


def test_update_employee_ktp_npwp_bisa_dikoreksi_dan_divalidasi(client):
    admin = _auth_header(client)
    emp = client.post("/api/v1/employees", headers=admin, json={"full_name": "Koreksi"}).json()

    bad = client.patch(f"/api/v1/employees/{emp['id']}", headers=admin, json={"npwp_no": "12"})
    assert bad.status_code == 422

    ok = client.patch(
        f"/api/v1/employees/{emp['id']}",
        headers=admin,
        json={"ktp_no": "3578010101900001", "npwp_no": "091234567890000", "phone": "081234567890"},
    )
    assert ok.status_code == 200, ok.text
    assert ok.json()["ktp_no"] == "3578010101900001"
    assert ok.json()["npwp_no"] == "091234567890000"


# ---------- ISSUE-007: Overview per role ----------


def test_overview_hr_tidak_menerima_angka_crm_dan_finance(client):
    admin = _auth_header(client)
    lead = client.post(
        "/api/v1/leads",
        headers=admin,
        json={"company_name": "PT Rahasia Pipeline", "estimated_value": 1_000_000_000},
    )
    assert lead.status_code in (200, 201), lead.text

    full = client.get("/api/v1/overview", headers=admin).json()
    assert full["leads"]["pipeline_value_idr"] > 0

    hr = _create_account(client, "hr-overview@example.com", role="hr")
    resp = client.get("/api/v1/overview", headers=hr)
    assert resp.status_code == 200, resp.text
    data = resp.json()
    assert data["leads"]["pipeline_value_idr"] == 0
    assert data["leads"]["total"] == 0
    assert data["finance"]["revenue_mtd"] == 0
    assert data["finance"]["revenue_by_month"] == []
    assert data["operations"]["profit_by_client"] == []
    # Data yang memang ranah HR tetap ada.
    assert data["people"]["total_employees"] == full["people"]["total_employees"]


# ---------- ISSUE-008: notifikasi cuti ----------


def test_notifikasi_cuti_memakai_label_dan_tanggal_terbaca(client):
    admin = _auth_header(client)
    emp = client.post("/api/v1/employees", headers=admin, json={"full_name": "Pemohon"}).json()
    headers = _create_karyawan(client)
    _link_employee(client, emp["id"])

    created = _submit_leave(
        client, headers, start="2026-12-14", end="2026-12-15", leave_type="cuti_tahunan"
    )
    assert created.status_code == 201, created.text

    notif = next(
        n
        for n in client.get("/api/v1/me/notifications", headers=admin).json()
        if n["title"] == "Pengajuan cuti/izin baru"
    )
    assert "Cuti Tahunan 14 Des 2026 s.d. 15 Des 2026" in notif["body"]
    assert "cuti_tahunan" not in notif["body"]
    assert notif["entity_type"] == "leave_request"


# ---------- ISSUE-011: rentang gaji job order ----------


def test_job_order_gaji_min_melebihi_max_ditolak(client):
    admin = _auth_header(client)
    cid = _client_id(client, admin)
    resp = client.post(
        "/api/v1/recruitment/job-orders",
        headers=admin,
        json={
            "client_id": cid,
            "title": "Salah Rentang",
            "salary_min": 10_000_000,
            "salary_max": 5_000_000,
        },
    )
    assert resp.status_code == 422
    assert "Gaji min tidak boleh melebihi gaji max" in resp.text

    neg = client.post(
        "/api/v1/recruitment/job-orders",
        headers=admin,
        json={"client_id": cid, "title": "Headcount Nol", "headcount": 0},
    )
    assert neg.status_code == 422


def test_job_order_update_parsial_tetap_cek_rentang(client):
    admin = _auth_header(client)
    cid = _client_id(client, admin)
    jo_id = _create_jo(client, admin, cid)  # 4.5jt - 5.5jt

    bad = client.patch(
        f"/api/v1/recruitment/job-orders/{jo_id}", headers=admin, json={"salary_min": 9_000_000}
    )
    assert bad.status_code == 422, bad.text

    ok = client.patch(
        f"/api/v1/recruitment/job-orders/{jo_id}", headers=admin, json={"salary_max": 9_000_000}
    )
    assert ok.status_code == 200, ok.text
