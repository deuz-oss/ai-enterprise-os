"""Audit 2026-11-11 §15 #2: penolakan aturan bisnis yang sering ditemui
membawa `X-Error-Code` stabil supaya UI bisa menjelaskan aturan dan langkah
berikutnya. Pesan `detail` tidak berubah."""

from app.core import errors

from tests.conftest import _auth_header
from tests.test_accounting import _entry_payload


def test_run_payroll_periode_sama_diberi_kode(client):
    headers = _auth_header(client)
    body = {"year": 2026, "month": 4}
    assert client.post("/api/v1/payroll/runs", headers=headers, json=body).status_code == 201
    dup = client.post("/api/v1/payroll/runs", headers=headers, json=body)
    assert dup.status_code == 409
    assert dup.headers["X-Error-Code"] == errors.PAYROLL_RUN_EXISTS
    assert "sudah ada" in dup.json()["detail"]


def test_invoice_tanpa_payroll_diberi_kode(client):
    headers = _auth_header(client)
    cid = client.post("/api/v1/clients", headers=headers, json={"name": "PT Kosong"}).json()["id"]
    resp = client.post(
        "/api/v1/finance/invoices/generate",
        headers=headers,
        json={"client_id": cid, "year": 2030, "month": 1, "fee_amount": 1_000_000},
    )
    assert resp.status_code == 422
    assert resp.headers["X-Error-Code"] == errors.INVOICE_NO_PAYROLL


def test_jurnal_di_periode_tertutup_diberi_kode(client):
    headers = _auth_header(client)
    closed = client.post("/api/v1/accounting/periods/2026/2/close", headers=headers)
    assert closed.status_code == 200, closed.text
    resp = client.post(
        "/api/v1/accounting/journal", headers=headers, json=_entry_payload(entry_date="2026-02-10")
    )
    assert resp.status_code == 422
    assert resp.headers["X-Error-Code"] == errors.ACCOUNTING_PERIOD_CLOSED
