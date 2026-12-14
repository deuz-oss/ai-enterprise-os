"""PPh 21 pegawai tetap sesuai PMK 168/2023.

- Bruto TER termasuk premi JKK, JKM, dan BPJS Kesehatan pemberi kerja.
- Desember (masa pajak terakhir) dihitung pasal 17 setahun: bruto - biaya
  jabatan - iuran JHT & JP karyawan - PTKP, dikurangi TER Januari-November.
"""

from decimal import Decimal

from app.modules.bpjs.engine import compute_contribution
from app.modules.payroll.tax import (
    TaxProfile,
    biaya_jabatan,
    compute_pph21_masa_terakhir,
    compute_pph21_setahun,
    compute_ter,
)

from tests.conftest import _auth_header


def test_biaya_jabatan_lima_persen_maks_500rb_sebulan():
    assert biaya_jabatan(60_000_000, 12) == 3_000_000
    assert biaya_jabatan(240_000_000, 12) == 6_000_000
    # Bekerja 3 bulan: batasnya Rp1,5 juta, bukan Rp6 juta.
    assert biaya_jabatan(90_000_000, 3) == 1_500_000


def test_pph21_setahun_kurangi_biaya_jabatan_dan_iuran_pensiun():
    # 10jt x 12, TK/0: neto = 120jt - 6jt - 3,6jt = 110,4jt; PKP 56,4jt x 5%.
    tk0 = TaxProfile("tk", 0)
    assert compute_pph21_setahun(120_000_000, 3_600_000, 12, tk0) == 2_820_000
    # Kelebihan potong dikembalikan -> hasil negatif.
    assert compute_pph21_masa_terakhir(120_000_000, 3_600_000, 12, 3_000_000, tk0) == -180_000
    assert compute_pph21_masa_terakhir(120_000_000, 3_600_000, 12, 2_500_000, tk0) == 320_000


def _employee(client, headers, salary):
    resp = client.post(
        "/api/v1/employees",
        headers=headers,
        json={"full_name": "Pegawai PMK 168", "base_salary": salary},
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _generate(client, headers, year, month):
    run = client.post("/api/v1/payroll/runs", headers=headers, json={"year": year, "month": month})
    assert run.status_code == 201, run.text
    resp = client.post(
        f"/api/v1/payroll/runs/{run.json()['id']}/generate",
        headers=headers,
        json={"bpjs_enabled": True},
    )
    assert resp.status_code == 201, resp.text
    return run.json(), resp.json()[0]


def test_ter_memakai_bruto_plus_premi_dan_desember_direkonsiliasi(client):
    headers = _auth_header(client)
    salary = 15_000_000
    emp = _employee(client, headers, salary)
    tk0 = TaxProfile("tk", 0)
    bpjs = compute_contribution(Decimal(salary))
    premi = Decimal(bpjs.jkk + bpjs.jkm + bpjs.kes_employer)
    iuran = Decimal(bpjs.jht_employee + bpjs.jp_employee)

    _, okt = _generate(client, headers, 2027, 10)
    _, nov = _generate(client, headers, 2027, 11)
    for slip in (okt, nov):
        assert slip["pph21_method"] == "ter"
        assert Decimal(str(slip["tax_pph21"])) == compute_ter(salary + premi, tk0)

    des_run, des = _generate(client, headers, 2027, 12)
    sudah_dipotong = Decimal(str(okt["tax_pph21"])) + Decimal(str(nov["tax_pph21"]))
    expected = compute_pph21_masa_terakhir((salary + premi) * 3, iuran * 3, 3, sudah_dipotong, tk0)
    assert des["pph21_method"] == "pasal17"
    assert Decimal(str(des["tax_pph21"])) == expected
    # TER Okt-Nov memotong lebih dari pajak setahun -> Desember mengembalikan.
    assert expected < 0
    assert Decimal(str(des["net_pay"])) > Decimal(str(okt["net_pay"]))

    # Edit komponen Desember menghitung ulang dengan rekonsiliasi yang sama.
    row = next(
        r
        for r in client.get(f"/api/v1/payroll/runs/{des_run['id']}/saltab", headers=headers).json()
        if r["employee_id"] == emp["id"]
    )
    added = client.post(
        f"/api/v1/payroll/slips/{row['payslip_id']}/components",
        headers=headers,
        json={"ctype": "earnings", "code": "bonus", "name": "Bonus", "amount": 30_000_000},
    )
    assert added.status_code == 201, added.text
    slips = client.get(f"/api/v1/payroll/runs/{des_run['id']}/slips", headers=headers).json()
    des2 = next(s for s in slips if s["employee_id"] == emp["id"])
    expected2 = compute_pph21_masa_terakhir(
        (salary + premi) * 3 + 30_000_000, iuran * 3, 3, sudah_dipotong, tk0
    )
    assert Decimal(str(des2["tax_pph21"])) == expected2

    pdf = client.get(
        f"/api/v1/payroll/runs/{des_run['id']}/bukti-potong/{emp['id']}/pdf", headers=headers
    )
    assert pdf.status_code == 200, pdf.text
