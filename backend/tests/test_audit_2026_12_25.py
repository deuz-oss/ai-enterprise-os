"""Regresi temuan audit menyeluruh 2026-12-25 (rincian di CHANGELOG)."""

import io
from datetime import date
from unittest.mock import patch

import pytest
from app.core.db_errors import register_db_error_handlers
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import DataError, IntegrityError, OperationalError

from tests.conftest import _auth_header
from tests.test_payroll_dua_jalur import _setup

ACC = "/api/v1/accounting"


def _accounts(client, headers) -> dict[str, str]:
    rows = client.get(f"{ACC}/accounts", headers=headers).json()
    return {a["code"]: a["id"] for a in rows}


def _journal(client, headers, day, debit, credit, amount):
    resp = client.post(
        f"{ACC}/journal",
        headers=headers,
        json={
            "entry_date": day,
            "description": "uji",
            "lines": [
                {"account_code": debit, "debit": amount, "credit": 0},
                {"account_code": credit, "debit": 0, "credit": amount},
            ],
        },
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def _balance_sheet(client, headers, as_of) -> dict:
    return client.get(
        f"{ACC}/reports/balance-sheet", headers=headers, params={"as_of": as_of}
    ).json()


def _asset(client, headers, **kw) -> dict:
    body = {
        "name": "Laptop",
        "asset_account_id": _accounts(client, headers)["1-2000"],
        "cost": 12_000_000,
        "useful_life_months": 12,
        "acquisition_date": "2026-01-05",
        **kw,
    }
    resp = client.post(f"{ACC}/assets", headers=headers, json=body)
    assert resp.status_code == 201, resp.text
    return resp.json()


def _depreciate(client, headers, asset_id, year, month):
    return client.post(
        f"{ACC}/assets/{asset_id}/depreciate",
        headers=headers,
        json={"year": year, "month": month},
    )


# ---------- Penolakan database -> 4xx ----------


class _Orig(Exception):
    def __init__(self, text: str, sqlstate: str | None = None):
        super().__init__(text)
        self.sqlstate = sqlstate


@pytest.mark.parametrize(
    ("exc", "status", "needle"),
    [
        (IntegrityError("", {}, _Orig("NOT NULL constraint failed: users.name")), 422, "'name'"),
        (IntegrityError("", {}, _Orig("x", "23502")), 422, "wajib"),
        (IntegrityError("", {}, _Orig("UNIQUE constraint failed: a.b")), 409, "sudah ada"),
        (IntegrityError("", {}, _Orig("x", "23505")), 409, "sudah ada"),
        (IntegrityError("", {}, _Orig("x", "23503")), 409, "dirujuk"),
        (DataError("", {}, _Orig("x", "22001")), 422, "terlalu panjang"),
        (DataError("", {}, _Orig("x", "22003")), 422, "di luar batas"),
    ],
)
def test_db_rejection_becomes_client_error(exc, status, needle):
    app = FastAPI()
    register_db_error_handlers(app)

    @app.get("/x")
    def _raise():
        raise exc

    resp = TestClient(app, raise_server_exceptions=False).get("/x")
    assert resp.status_code == status
    assert needle in resp.json()["detail"]


def test_other_db_errors_stay_500():
    app = FastAPI()
    register_db_error_handlers(app)

    @app.get("/x")
    def _raise():
        raise OperationalError("", {}, _Orig("koneksi putus"))

    assert TestClient(app, raise_server_exceptions=False).get("/x").status_code == 500


@pytest.mark.parametrize(
    "path",
    [
        "/accounting/trial-balance?year=99999",
        "/accounting/reports/balance-sheet?as_of=bukan-tanggal",
        "/accounting/purchases?status=ngawur",
        "/accounting/cashbank/statement?status=ngawur",
        "/finance/cashflow?year=0",
        "/bpjs/contributions/2026/13",
        "/billing/transactions?offset=-1",
    ],
)
def test_out_of_range_query_is_422(client, path):
    assert client.get(f"/api/v1{path}", headers=_auth_header(client)).status_code == 422


# ---------- Akunting ----------


def test_balance_sheet_balances_with_expenses(client):
    """Beban dulu DITAMBAHKAN ke laba, jadi neraca tidak pernah seimbang."""
    headers = _auth_header(client)
    _journal(client, headers, "2026-03-01", "1-1100", "3-1000", 50_000_000)
    _journal(client, headers, "2026-03-02", "1-1100", "4-1000", 10_000_000)
    _journal(client, headers, "2026-03-03", "5-1000", "1-1100", 4_000_000)
    bs = _balance_sheet(client, headers, "2026-12-31")
    assert bs["net_income"] == 6_000_000
    assert bs["assets"]["total"] == bs["liabilities"]["total"] + bs["equity"]["total"] == 56_000_000


def test_ledger_carries_opening_balance(client):
    headers = _auth_header(client)
    _journal(client, headers, "2025-06-01", "1-1100", "4-1000", 7_000_000)
    _journal(client, headers, "2026-02-01", "1-1100", "4-1000", 1_000_000)
    bank = client.get(f"{ACC}/ledger/1-1100", headers=headers, params={"year": 2026}).json()
    assert bank["opening_balance"] == 7_000_000
    assert bank["lines"][-1]["balance"] == 8_000_000
    # Akun laba rugi mulai dari nol tiap tahun.
    revenue = client.get(f"{ACC}/ledger/4-1000", headers=headers, params={"year": 2026}).json()
    assert revenue["opening_balance"] == 0
    assert revenue["lines"][-1]["balance"] == 1_000_000


def test_indirect_cash_flow_matches_cash_movement(client):
    """Dengan aset & penyusutan, dulu arus kas selisih dari mutasi kas."""
    headers = _auth_header(client)
    _journal(client, headers, "2026-01-02", "1-1100", "3-1000", 50_000_000)
    _journal(client, headers, "2026-01-02", "1-1100", "3-3000", 2_000_000)
    asset = _asset(client, headers)
    for month in (1, 2, 3):
        assert _depreciate(client, headers, asset["id"], 2026, month).status_code == 200
    _journal(client, headers, "2026-04-01", "1-1200", "4-1000", 9_000_000)

    cash = sum(
        row["amount"]
        for row in _balance_sheet(client, headers, "2026-12-31")["assets"]["rows"]
        if row["account_code"] in ("1-1000", "1-1100")
    )
    flow = client.get(
        f"{ACC}/reports/cash-flow-indirect", headers=headers, params={"year": 2026}
    ).json()
    assert flow["operating_activities"]["add_depreciation"] == 3_000_000
    assert flow["investing_activities"]["net_investing"] == -12_000_000
    assert flow["net_change_cash"] == cash == 40_000_000


def test_depreciation_cannot_repeat_an_older_month(client):
    headers = _auth_header(client)
    asset = _asset(client, headers)
    assert _depreciate(client, headers, asset["id"], 2025, 12).status_code == 422
    for month in (1, 2):
        assert _depreciate(client, headers, asset["id"], 2026, month).status_code == 200
    assert _depreciate(client, headers, asset["id"], 2026, 1).status_code == 409
    row = client.get(f"{ACC}/assets", headers=headers).json()[0]
    assert row["accumulated_depreciation"] == 2_000_000
    assert row["last_depreciated_ym"] == "2026-02"


def test_depreciation_last_month_takes_rounding_remainder(client):
    headers = _auth_header(client)
    asset = _asset(client, headers, cost=1_000_000, useful_life_months=3)
    amounts = [
        _depreciate(client, headers, asset["id"], 2026, m).json()["depreciation"] for m in (1, 2, 3)
    ]
    assert amounts == [333_333, 333_333, 333_334]
    assert client.get(f"{ACC}/assets", headers=headers).json()[0]["book_value"] == 0


def test_fractional_bill_and_disposal_are_journaled(client):
    headers = _auth_header(client)
    acc = _accounts(client, headers)
    bill = client.post(
        f"{ACC}/purchases",
        headers=headers,
        json={
            "vendor_name": "PT Pecahan",
            "expense_account_id": acc["5-9000"],
            "amount": 1000.5,
            "ppn_rate": 0.11,
            "entry_date": "2026-03-01",
        },
    )
    assert bill.status_code == 201, bill.text
    asset = _asset(client, headers, cost=1_000_000.4)
    resp = client.post(
        f"{ACC}/assets/{asset['id']}/dispose", headers=headers, json={"proceeds": 250_000.7}
    )
    assert resp.status_code == 200, resp.text
    year = date.today().year
    events = {
        e["event_code"]
        for y in {2026, year}
        for e in client.get(f"{ACC}/journal", headers=headers, params={"year": y}).json()
    }
    assert {"purchase_received", "asset_disposed"} <= events, events
    bs = _balance_sheet(client, headers, "2100-12-31")
    assert bs["assets"]["total"] == pytest.approx(
        bs["liabilities"]["total"] + bs["equity"]["total"], abs=0.01
    )


def test_closed_period_rejects_transactions_instead_of_skipping_journal(client):
    headers = _auth_header(client)
    acc = _accounts(client, headers)
    assert client.post(f"{ACC}/periods/2026/2/close", headers=headers).status_code == 200
    resp = client.post(
        f"{ACC}/cashbank/transactions",
        headers=headers,
        json={
            "tx_type": "penerimaan",
            "bank_account_id": acc["1-1100"],
            "amount": 1000,
            "tx_date": "2026-02-10",
        },
    )
    assert resp.status_code == 422
    assert "ditutup" in resp.json()["detail"]
    listed = client.get(
        f"{ACC}/cashbank/transactions", headers=headers, params={"year": 2026, "month": 2}
    )
    assert listed.json() == []


def test_bank_transaction_rejects_same_counter_account(client):
    headers = _auth_header(client)
    bank = _accounts(client, headers)["1-1100"]
    resp = client.post(
        f"{ACC}/cashbank/transactions",
        headers=headers,
        json={
            "tx_type": "transfer_antar_rekening",
            "bank_account_id": bank,
            "counter_account_id": bank,
            "amount": 1000,
        },
    )
    assert resp.status_code == 422


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("1500000", 1_500_000),
        ("1.500.000", 1_500_000),
        ("1.500.000,00", 1_500_000),
        ("1,500,000.00", 1_500_000),
        ("Rp 350.000", 350_000),
        ("1500000,50", 1_500_000),
        ("1500000.00", 1_500_000),
        ("", 0),
    ],
)
def test_statement_amount_formats(raw, expected):
    from app.modules.accounting.bank_statement import _parse_amount

    assert _parse_amount(raw, "mutasi_masuk") == expected


@pytest.mark.parametrize("raw", ["inf", "nan", "abc", "-5", "9" * 20])
def test_statement_amount_rejects_garbage(raw):
    from app.modules.accounting.bank_statement import _parse_amount

    with pytest.raises(ValueError):
        _parse_amount(raw, "mutasi_masuk")


def test_ignored_statement_line_can_be_restored(client):
    headers = _auth_header(client)
    csv = "tanggal;keterangan;mutasi_masuk;mutasi_keluar\n2026-08-05;TRANSFER;1.500.000,00;0\n"
    resp = client.post(
        f"{ACC}/cashbank/statement/import",
        headers=headers,
        files={"file": ("m.csv", io.BytesIO(csv.encode()), "text/csv")},
    )
    assert resp.json()["inserted"] == 1, resp.text
    line = client.get(f"{ACC}/cashbank/statement", headers=headers).json()[0]
    assert line["amount_in"] == 1_500_000
    url = f"{ACC}/cashbank/statement/{line['id']}"
    assert client.post(f"{url}/ignore", headers=headers).json()["status"] == "diabaikan"
    assert client.post(f"{url}/unmatch", headers=headers).json()["status"] == "belum_cocok"


def test_executive_summary_reports_template_source_without_ai(client):
    headers = _auth_header(client)
    body = client.get(f"{ACC}/ai/executive-summary", headers=headers, params={"year": 2026}).json()
    assert body["source"] == "template"


# ---------- Payroll, payment request, invoice ----------


def _run(client, headers, month, **kw) -> str:
    resp = client.post(
        "/api/v1/payroll/runs", headers=headers, json={"year": 2026, "month": month, **kw}
    )
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def _generate(client, headers, run_id):
    return client.post(f"/api/v1/payroll/runs/{run_id}/generate", headers=headers, json={})


def test_employee_is_not_paid_twice_in_one_period(client):
    admin, client_id, emp = _setup(client)
    client.post(
        "/api/v1/employees", headers=admin, json={"full_name": "Staf", "base_salary": 4_000_000}
    )
    proyek = _run(client, admin, 6, run_type="proyek", client_id=client_id)
    assert _generate(client, admin, proyek).status_code == 201
    internal = _run(client, admin, 6)
    slips = _generate(client, admin, internal)
    assert slips.status_code == 201, slips.text
    assert emp["id"] not in [s["employee_id"] for s in slips.json()]
    assert len(slips.json()) == 1

    # Tagihan klien memakai run proyeknya, bukan run umum yang melewatinya.
    inv = client.post(
        "/api/v1/finance/invoices/generate",
        headers=admin,
        json={"client_id": client_id, "year": 2026, "month": 6},
    )
    assert inv.status_code == 201, inv.text
    assert inv.json()["payroll_run_id"] == proyek
    assert inv.json()["payroll_total"] == 5_000_000


def test_released_hold_is_not_expensed_or_billed_again(client):
    admin, client_id, emp = _setup(client)

    def _slip(run_id):
        return client.get(f"/api/v1/payroll/runs/{run_id}/slips", headers=admin).json()[0]

    first = _run(client, admin, 5)
    assert _generate(client, admin, first).status_code == 201
    hold = client.post(
        f"/api/v1/payroll/slips/{_slip(first)['id']}/holds",
        headers=admin,
        json={"amount": 1_000_000, "reason": "Dokumen belum lengkap"},
    )
    assert hold.status_code == 201, hold.text
    assert client.post(f"/api/v1/payroll/runs/{first}/finalize", headers=admin).status_code == 200

    second = _run(client, admin, 6)
    assert _generate(client, admin, second).status_code == 201
    released = client.post(
        f"/api/v1/payroll/slips/{_slip(second)['id']}/holds/{hold.json()['id']}/release",
        headers=admin,
    )
    assert released.status_code == 200, released.text
    assert client.post(f"/api/v1/payroll/runs/{second}/finalize", headers=admin).status_code == 200

    trial = client.get(
        f"{ACC}/trial-balance", headers=admin, params={"year": date.today().year}
    ).json()
    totals = {r["account_code"]: r for r in trial}
    assert totals["5-1000"]["total_debit"] == 10_000_000
    clearing = totals["2-1400"]
    assert clearing["total_credit"] - clearing["total_debit"] == 0

    inv = client.post(
        "/api/v1/finance/invoices/generate",
        headers=admin,
        json={"client_id": client_id, "year": 2026, "month": 6},
    ).json()
    assert inv["payroll_total"] == 5_000_000


def test_payment_requests_cannot_exceed_run_total(client):
    from tests.test_payment_request import _finalized_run

    headers = _auth_header(client)
    run = _finalized_run(client, headers)

    def _create(**kw):
        return client.post(
            "/api/v1/payment-requests",
            headers=headers,
            json={"pr_type": "internal", "payroll_run_id": run["id"], **kw},
        )

    assert _create(amount=1_000_000_000).status_code == 422
    assert _create(amount=1_000_000).status_code == 201
    assert _create().status_code == 201  # sisanya
    again = _create()
    assert again.status_code == 409, again.text
    # Tanpa payroll run, nominal wajib.
    empty = client.post(
        "/api/v1/payment-requests", headers=headers, json={"pr_type": "internal", "amount": 0}
    )
    assert empty.status_code == 422


def test_cancelled_invoice_reverses_its_journal(client):
    admin, client_id, _ = _setup(client)
    assert _generate(client, admin, _run(client, admin, 6)).status_code == 201
    inv = client.post(
        "/api/v1/finance/invoices/generate",
        headers=admin,
        json={"client_id": client_id, "year": 2026, "month": 6, "fee_amount": 500_000},
    ).json()
    today = date.today().isoformat()
    assert _balance_sheet(client, admin, today)["net_income"] == 5_500_000
    # Pendapatan tercatat pada dimensi kliennya.
    by_client = client.get(
        f"{ACC}/reports/profit-by-client", headers=admin, params={"year": date.today().year}
    ).json()
    assert by_client[0]["revenue"] == 5_500_000

    url = f"/api/v1/finance/invoices/{inv['id']}"
    assert client.patch(url, headers=admin, json={"status": "dibatalkan"}).status_code == 200
    bs = _balance_sheet(client, admin, today)
    assert bs["net_income"] == 0
    assert bs["assets"]["total"] == 0
    assert client.patch(url, headers=admin, json={"status": "terkirim"}).status_code == 409


def test_rates_reject_malformed_tax_tables(client):
    headers = _auth_header(client)
    good = [[60_000_000, 0.05], [None, 0.15]]
    base = {"effective_from": "2030-01-01", "ter_a": good, "ter_b": good, "ter_c": good}
    for bad in ("teks", [], [[1, 0.1]], [[5, 0.1], [3, 0.1], [None, 0.2]], [[None, 5]], [[None]]):
        resp = client.post(
            "/api/v1/rates/pph21", headers=headers, json={**base, "pasal17_brackets": bad}
        )
        assert resp.status_code == 422, (bad, resp.text)
    resp = client.post(
        "/api/v1/rates/pph21", headers=headers, json={**base, "pasal17_brackets": good}
    )
    assert resp.status_code == 201, resp.text


# ---------- HRD, absensi ----------


def test_codes_stay_unique_after_delete(client):
    headers = _auth_header(client)

    def _emp(name):
        resp = client.post("/api/v1/employees", headers=headers, json={"full_name": name})
        assert resp.status_code == 201, resp.text
        return resp.json()

    first, second = _emp("A"), _emp("B")
    assert client.delete(f"/api/v1/employees/{first['id']}", headers=headers).status_code == 204
    third = _emp("C")
    assert third["employee_no"] == "EMP-0003"
    assert third["referral_code"] != second["referral_code"]


def test_contract_alpha_labels_go_past_z():
    from app.modules.hrd.service import _alpha_label

    assert [_alpha_label(i) for i in (0, 25, 26, 51, 52)] == ["a", "z", "aa", "az", "ba"]


def test_clock_in_after_preapproved_overtime(client, db_engine):
    """Lembur ESS yang disetujui lebih dulu membuat baris `hadir` tanpa jam
    masuk; clock-in hari itu dulu ditolak 409."""
    from types import SimpleNamespace
    from uuid import UUID, uuid4

    from app.modules.attendance.service import sync_overtime_record
    from app.modules.hrd.models import Employee
    from sqlalchemy.orm import Session

    from tests.test_mobile_absensi import _clock, _setup_linked_karyawan

    _, emp, emp_id = _setup_linked_karyawan(client)
    with Session(db_engine) as db:
        from app.core.tenancy import set_tenant

        set_tenant(db.get(Employee, UUID(emp_id)).tenant_id)
        sync_overtime_record(
            db,
            SimpleNamespace(
                id=uuid4(), employee_id=UUID(emp_id), date=date.today(), requested_hours=2
            ),
        )
        set_tenant(None)
    with (
        patch("app.modules.ess.service.storage.put_object"),
        patch("app.core.geocoding.reverse_geocode", return_value=None),
    ):
        assert _clock(client, emp, "out").status_code == 409
        assert _clock(client, emp, "in").status_code == 200
        assert _clock(client, emp, "in").status_code == 409
        assert _clock(client, emp, "out").status_code == 200


def test_process_timezone_is_wib():
    import os
    import time

    if os.environ.get("TZ") != "WIB-7":
        pytest.skip("TZ diatur dari luar")
    assert time.localtime().tm_gmtoff == 7 * 3600


# ---------- Rekrutmen & job portal ----------


def _pipeline(client, headers, *, jobs=1):
    client_id = client.post("/api/v1/clients", headers=headers, json={"name": "PT P"}).json()["id"]
    cand = client.post(
        "/api/v1/recruitment/candidates", headers=headers, json={"full_name": "Kandidat"}
    ).json()
    job_ids, placements = [], []
    for i in range(jobs):
        jo = client.post(
            "/api/v1/recruitment/job-orders",
            headers=headers,
            json={"client_id": client_id, "title": f"JO {i}", "headcount": 1},
        ).json()
        job_ids.append(jo["id"])
        placements.append(
            client.post(
                "/api/v1/recruitment/placements",
                headers=headers,
                json={"candidate_id": cand["id"], "job_order_id": jo["id"]},
            ).json()["id"]
        )
    return cand["id"], job_ids, placements


def _move(client, headers, placement_id, status):
    resp = client.patch(
        f"/api/v1/recruitment/placements/{placement_id}", headers=headers, json={"status": status}
    )
    assert resp.status_code == 200, resp.text


def _candidate_status(client, headers, cand_id):
    return client.get(f"/api/v1/recruitment/candidates/{cand_id}", headers=headers).json()["status"]


def test_candidate_fails_only_when_no_live_placement_left(client):
    headers = _auth_header(client)
    cand, _, (first, second) = _pipeline(client, headers, jobs=2)
    _move(client, headers, first, "gagal")
    assert _candidate_status(client, headers, cand) == "screening"
    _move(client, headers, second, "gagal")
    assert _candidate_status(client, headers, cand) == "gagal"
    _move(client, headers, second, "screening")
    assert _candidate_status(client, headers, cand) == "screening"


def test_job_order_reopens_when_onboarded_placement_falls_through(client):
    headers = _auth_header(client)
    _, (jo,), (placement,) = _pipeline(client, headers)

    def _jo_status():
        return client.get(f"/api/v1/recruitment/job-orders/{jo}", headers=headers).json()["status"]

    _move(client, headers, placement, "onboarded")
    assert _jo_status() == "filled"
    offer = client.post(
        f"/api/v1/recruitment/placements/{placement}/offering",
        headers=headers,
        json={"signer_name": "A", "signer_email": "a@contoh.co.id", "offered_salary": 5_000_000},
    )
    assert offer.status_code == 409, offer.text
    _move(client, headers, placement, "dibatalkan")
    assert _jo_status() == "screening"


def test_public_apply_does_not_overwrite_existing_candidate(client):
    """Siapa pun yang tahu email kandidat bisa memanggil endpoint publik ini."""
    from tests.test_job_portal import _create_client, _create_public_job_order

    admin = _auth_header(client)
    ids = [
        client.post(
            "/api/v1/recruitment/candidates",
            headers=admin,
            json={"full_name": name, "email": "Siti@Contoh.co.id", "phone": "0811"},
        ).json()["id"]
        for name in ("Siti Asli", "Siti Kembar")
    ]
    jo = _create_public_job_order(client, admin, _create_client(client, admin))
    extracted = {"full_name": "Penipu", "phone": "08999999999", "domisili": "Medan"}
    with patch("app.modules.talentpool.service.extract_profile", return_value=extracted):
        resp = client.post(
            f"/api/v1/public/default/job-orders/{jo['id']}/apply",
            data={"full_name": "Penipu", "email": "siti@contoh.co.id", "consent": "true"},
            files={"file": ("cv.png", b"png", "image/png")},
        )
    assert resp.status_code == 200, resp.text
    rows = [client.get(f"/api/v1/recruitment/candidates/{i}", headers=admin).json() for i in ids]
    assert [r["full_name"] for r in rows] == ["Siti Asli", "Siti Kembar"]
    assert [r["phone"] for r in rows] == ["0811", "0811"]
    # Hanya kolom kosong yang terisi, di satu kandidat (keduanya dibuat pada
    # detik yang sama, jadi mana yang "tertua" tidak pasti di SQLite).
    assert sorted(str(r["city"]) for r in rows) == ["Medan", "None"]


# ---------- Presales ----------


def test_quotation_does_not_reopen_won_lead(client):
    from tests.test_presales import _create_lead, _create_quotation

    headers = _auth_header(client)
    lead = _create_lead(client, headers)
    client.patch(f"/api/v1/leads/{lead['id']}", headers=headers, json={"stage": "deal"})
    _create_quotation(client, headers, lead["id"])
    assert client.get(f"/api/v1/leads/{lead['id']}", headers=headers).json()["stage"] == "deal"


def test_failed_esign_leaves_agreement_sendable(client):
    from fastapi import HTTPException

    from tests.test_presales import _create_agreement

    headers = _auth_header(client)
    agreement = _create_agreement(client, headers)
    url = f"/api/v1/agreements/{agreement['id']}"
    client.post(f"{url}/submit-review", headers=headers)
    client.post(f"{url}/approve", headers=headers)
    with patch("app.modules.esign.service.get_adapter", side_effect=HTTPException(503, "TTE mati")):
        resp = client.post(
            f"{url}/send-esign",
            headers=headers,
            json={"signer_name": "Budi", "signer_email": "budi@klien.co.id"},
        )
    assert resp.status_code == 503
    assert client.get(url, headers=headers).json()["status"] == "approved"


def test_lead_import_failed_row_leaves_nothing_behind(client):
    headers = _auth_header(client)
    for _ in range(2):
        client.post("/api/v1/companies", headers=headers, json={"name": "PT Kembar"})
    csv = (
        "company_name;contact_name;estimated_value\n"
        "PT Rusak;Budi;nan\nPT Rusak2;Budi;abc\nPT Kembar;Ani;1000\n"
    )
    resp = client.post(
        "/api/v1/companies/import",
        headers=headers,
        files={"file": ("l.csv", io.BytesIO(csv.encode()), "text/csv")},
    )
    assert resp.status_code in (200, 201), resp.text
    assert resp.json()["leads_created"] == 1
    assert resp.json()["companies_created"] == 0
    assert len(resp.json()["failed"]) == 2
    names = [c["name"] for c in client.get("/api/v1/companies", headers=headers).json()]
    assert not [n for n in names if n.startswith("PT Rusak")]


# ---------- Dashboard ----------


def _find(node, key):
    if isinstance(node, dict):
        if key in node:
            return node[key]
        node = list(node.values())
    if isinstance(node, list):
        return next((v for n in node if (v := _find(n, key)) is not None), None)
    return None


def test_dashboard_ignores_superseded_contracts(client):
    from datetime import timedelta

    headers = _auth_header(client)
    emp = client.post("/api/v1/employees", headers=headers, json={"full_name": "K"}).json()["id"]
    soon = (date.today() + timedelta(days=5)).isoformat()
    later = (date.today() + timedelta(days=400)).isoformat()

    def _contract(**kw):
        resp = client.post(
            f"/api/v1/employees/{emp}/contracts",
            headers=headers,
            json={"contract_type": "pkwt", **kw},
        )
        assert resp.status_code == 201, resp.text
        return resp.json()["id"]

    def _count():
        body = client.get("/api/v1/overview", headers=headers).json()
        return _find(body, "expiring_contracts_14d")

    old = _contract(contract_no="K-1", start_date="2026-01-01", end_date=soon)
    before = _count()
    _contract(contract_no="K-2", start_date=soon, end_date=later, previous_contract_id=old)
    after = _count()
    assert (before, after) == (1, 0), before


# ---------- Chat ----------


def _chat_channel(client, headers, name="Audit"):
    return client.post(
        "/api/v1/chat/channels", headers=headers, json={"name": name, "channel_type": "private"}
    ).json()["id"]


@pytest.mark.parametrize(
    ("content", "expected"),
    [
        ("@Worker tolong cek ini", 1),
        ("@channel tolong cek ini", 1),
        ("kirim ke vendor@t.co ya", 0),
        ("mantap @!", 0),
    ],
)
def test_mention_matches_intended_people_only(client, content, expected):
    from tests.test_chat_pinned_and_notify import _setup as _chat_setup

    users = _chat_setup(client)
    channel = _chat_channel(client, users["admin"])
    worker_id = next(
        u["id"]
        for u in client.get("/api/v1/auth/users", headers=users["admin"]).json()
        if u["email"] == "worker5@t.co"
    )
    base = f"/api/v1/chat/channels/{channel}"
    client.post(f"{base}/members", headers=users["admin"], json={"user_id": worker_id})
    sent = client.post(f"{base}/messages", headers=users["admin"], json={"content": content})
    assert sent.status_code == 201, sent.text
    rows = client.get("/api/v1/chat/channels", headers=users["worker"]).json()
    assert next(c for c in rows if c["id"] == channel)["mention_count"] == expected


def test_worker_may_call_aeos_and_type_email_address(client):
    from tests.test_chat_pinned_and_notify import _setup as _chat_setup

    users = _chat_setup(client)
    channel = _chat_channel(client, users["worker"])
    for content in ("@AEOS berapa sisa cuti saya", "email saya budi@contoh.co.id"):
        resp = client.post(
            f"/api/v1/chat/channels/{channel}/messages",
            headers=users["worker"],
            json={"content": content},
        )
        assert resp.status_code == 201, resp.text


def test_reply_must_belong_to_same_channel(client):
    headers = _auth_header(client)
    first, second = _chat_channel(client, headers, "A"), _chat_channel(client, headers, "B")
    root = client.post(
        f"/api/v1/chat/channels/{first}/messages", headers=headers, json={"content": "induk"}
    ).json()["id"]
    for parent in (root, "bukan-id"):
        resp = client.post(
            f"/api/v1/chat/channels/{second}/messages",
            headers=headers,
            json={"content": "balasan", "parent_id": parent},
        )
        assert resp.status_code == 404


# ---------- Google ----------


def test_google_sync_of_one_lead_does_not_shorten_history_of_another(client, monkeypatch):
    from datetime import UTC, datetime

    from tests.test_integrations import _connect_google

    headers = _auth_header(client)
    _connect_google(client, headers, monkeypatch)
    leads = [
        client.post(
            "/api/v1/leads",
            headers=headers,
            json={"company_name": f"PT G{i}", "contact_email": f"pic@g{i}.co.id"},
        ).json()["id"]
        for i in range(2)
    ]
    module = "app.modules.integrations.service.google_client"
    with (
        patch(f"{module}.list_gmail_messages", return_value=[]) as gmail,
        patch(f"{module}.list_calendar_events", return_value=[]),
    ):
        for lead in leads:
            resp = client.post(f"/api/v1/integrations/google/sync/{lead}", headers=headers)
            assert resp.status_code == 200, resp.text
    since = int(gmail.call_args.kwargs["query"].rsplit("after:", 1)[1])
    assert (datetime.now(UTC).timestamp() - since) / 86400 > 80
