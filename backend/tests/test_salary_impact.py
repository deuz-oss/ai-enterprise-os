"""Audit 2026-11-11 §15 #4: pratinjau dampak perubahan gaji pokok ke BPJS,
PPh 21, dan take-home sebelum disimpan. Deterministik; tidak menyimpan."""

from tests.conftest import _auth_header


def _employee(client, headers, salary: float) -> dict:
    emp = client.post(
        "/api/v1/employees",
        headers=headers,
        json={"full_name": "Sari Wulandari", "base_salary": salary},
    )
    assert emp.status_code == 201, emp.text
    return emp.json()


def _impact(client, headers, emp_id: str, salary: float):
    return client.post(
        f"/api/v1/employees/{emp_id}/salary-impact",
        headers=headers,
        json={"base_salary": salary},
    )


def test_kenaikan_gaji_menunjukkan_selisih_take_home_dan_biaya(client):
    headers = _auth_header(client)
    emp = _employee(client, headers, 5_000_000)
    resp = _impact(client, headers, emp["id"], 6_000_000)
    assert resp.status_code == 200, resp.text
    body = resp.json()
    lines = {line["key"]: line for line in body["lines"]}

    assert lines["base_salary"]["before"] == 5_000_000
    assert lines["base_salary"]["after"] == 6_000_000
    assert body["change_percent"] == 20.0
    # Kenaikan sebagian tersedot BPJS karyawan & PPh 21.
    assert 0 < lines["take_home"]["delta"] < 1_000_000
    assert lines["bpjs_employee"]["delta"] > 0
    assert lines["employer_cost"]["delta"] > 1_000_000  # gaji + BPJS perusahaan
    # Identitas: take-home = gaji - PPh 21 - BPJS karyawan - admin bank.
    for side in ("before", "after"):
        assert lines["take_home"][side] == (
            lines["base_salary"][side]
            - lines["pph21"][side]
            - lines["bpjs_employee"][side]
            - lines["bank_fee"][side]
        )
    assert any("karyawan menerima" in f["message"] for f in body["findings"])
    assert body["summary_source"] == "none"  # AI tidak dikonfigurasi di test

    # Tidak menyimpan apa pun.
    again = client.get(f"/api/v1/employees/{emp['id']}", headers=headers).json()
    assert again["base_salary"] == 5_000_000


def test_penurunan_dan_lonjakan_besar_diberi_peringatan(client):
    headers = _auth_header(client)
    emp = _employee(client, headers, 5_000_000)

    turun = _impact(client, headers, emp["id"], 4_000_000).json()
    assert any(f["severity"] == "warning" and "TURUN" in f["message"] for f in turun["findings"])

    salah_ketik = _impact(client, headers, emp["id"], 50_000_000).json()
    assert salah_ketik["change_percent"] == 900.0
    assert any("salah ketik" in f["message"] for f in salah_ketik["findings"])


def test_input_tidak_valid_dan_karyawan_tidak_ada(client):
    headers = _auth_header(client)
    emp = _employee(client, headers, 5_000_000)
    assert _impact(client, headers, emp["id"], -1).status_code == 422
    missing = "00000000-0000-0000-0000-000000000000"
    assert _impact(client, headers, missing, 1_000_000).status_code == 404
