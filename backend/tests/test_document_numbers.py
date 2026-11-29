"""Audit 2026-11-11 C9: nomor invoice & payment request dulu `COUNT(*) + 1`.
Kini MAX + 1 (urutan berjalan lintas tahun tetap) dengan retry bila bentrok."""

from app.modules.finance import service as finance_service
from app.modules.finance.models import Invoice
from sqlalchemy import select

from tests.conftest import _auth_header
from tests.test_finance import _seed_client_with_payroll


def _generate(client, headers, client_id):
    return client.post(
        "/api/v1/finance/invoices/generate",
        headers=headers,
        json={"client_id": client_id, "year": 2026, "month": 6, "fee_amount": 1_000_000},
    )


def _set_invoice_no(client, invoice_id, number):
    from uuid import UUID

    db = client.testing_session()
    try:
        inv = db.get(Invoice, UUID(invoice_id))
        inv.invoice_no = number
        db.commit()
    finally:
        db.close()


def test_nomor_invoice_dari_urutan_tertinggi_bukan_jumlah_baris(client):
    headers = _auth_header(client)
    a, _ = _seed_client_with_payroll(client, headers, name="PT A")
    first = _generate(client, headers, a)
    assert first.status_code == 201, first.text
    assert first.json()["invoice_no"].endswith("/0001")
    # Nomor lama dari tahun lalu dengan urutan lebih tinggi (mis. ada yang
    # dihapus di antaranya): COUNT+1 akan memberi 0002 lagi.
    _set_invoice_no(client, first.json()["id"], "INV/2025/0007")

    b = client.post("/api/v1/clients", headers=headers, json={"name": "PT B"}).json()["id"]
    run = client.post(
        "/api/v1/payroll/runs",
        headers=headers,
        json={"year": 2026, "month": 6, "run_type": "proyek", "client_id": b},
    )
    if run.status_code != 201:
        # Fallback: cukup cek fungsi nomor langsung.
        db = client.testing_session()
        try:
            assert finance_service._generate_invoice_no(db).endswith("/0008")
        finally:
            db.close()
        return
    second = _generate(client, headers, b)
    assert second.status_code == 201, second.text
    assert second.json()["invoice_no"].endswith("/0008")


def test_nomor_invoice_bentrok_dicoba_ulang(client, monkeypatch):
    headers = _auth_header(client)
    a, _ = _seed_client_with_payroll(client, headers, name="PT Bentrok")
    db = client.testing_session()
    try:
        taken = finance_service._generate_invoice_no(db)
    finally:
        db.close()
    real = finance_service._generate_invoice_no
    # Percobaan pertama selalu memberi nomor yang (nanti) sudah dipakai.
    calls: list[int] = []

    def flaky(db, bump=0):
        calls.append(bump)
        return taken if bump == 0 else real(db, bump)

    # Isi nomor `taken` lebih dulu lewat invoice dummy di klien lain.
    first = _generate(client, headers, a)
    assert first.json()["invoice_no"] == taken
    _set_invoice_no(client, first.json()["id"], taken)
    db = client.testing_session()
    try:
        monkeypatch.setattr(finance_service, "_generate_invoice_no", flaky)
        inv = db.scalars(select(Invoice)).one()
        clone = Invoice(
            client_id=inv.client_id,
            invoice_no="",
            year=2031,
            month=1,
            payroll_total=0,
            fee_amount=0,
            ppn_rate=0,
            ppn_amount=0,
            pph23_rate=0,
            pph23_amount=0,
            total_due=0,
            status=inv.status,
            issued_date=inv.issued_date,
            due_date=inv.due_date,
        )
        clone.tenant_id = inv.tenant_id
        finance_service._insert_with_number(
            db,
            clone,
            "invoice_no",
            lambda bump: finance_service._generate_invoice_no(db, bump),
            "uq_invoice_tenant_no",
        )
        db.commit()
        assert calls[:2] == [0, 1]
        assert clone.invoice_no != taken
    finally:
        db.close()
