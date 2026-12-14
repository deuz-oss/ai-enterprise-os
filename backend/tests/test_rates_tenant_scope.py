"""Tarif (PPh21/BPJS/billing/admin bank) milik tenant tidak bocor ke tenant lain.

Dulu keempat tabel tarif global penuh: admin tenant B yang menambah versi
PPh21 dengan tarif 90% langsung mengubah pajak di payroll tenant A.
"""

from datetime import date
from uuid import UUID

from app.core.tenancy import tenant_context
from app.modules.bpjs.engine import _get_bpjs_config
from app.modules.payroll.tax import _get_pph21_config
from app.modules.rates.service import get_bank_fee

from tests.conftest import _auth_header, _login_header, _platform_admin_header
from tests.test_apps import _provision_tenant, _seed_active_subscription

_PPH21_B = {
    "effective_from": "2026-02-01",
    "ptkp_diri": 1,
    "ptkp_kawin": 1,
    "ptkp_tanggungan": 1,
    "max_tanggungan": 3,
    "pasal17_brackets": [[None, 0.9]],
    "ter_a": [[None, 0.9]],
    "ter_b": [[None, 0.9]],
    "ter_c": [[None, 0.9]],
}

_BPJS_B = {
    "effective_from": "2026-02-01",
    "kesehatan_employer": 0.5,
    "kesehatan_employee": 0.5,
    "kesehatan_cap": 12_000_000,
    "jht_employer": 0.5,
    "jht_employee": 0.5,
    "jp_employer": 0.5,
    "jp_employee": 0.5,
    "jp_cap": 10_547_400,
    "jkm_rate": 0.5,
    "jkk_rates": {"1": 0.5},
    "default_jkk_category": 1,
}


def _two_tenants(client):
    a = _auth_header(client)
    platform = _platform_admin_header(client)
    tenant_b = _provision_tenant(client, platform, "tarif-b")
    tenant_b_id = tenant_b.get("id") or tenant_b.get("tenant", {}).get("id")
    _seed_active_subscription(client, tenant_b_id)
    b = _login_header(client, "admin-tarif-b@example.com", "rahasia-123")
    me_a = client.get("/api/v1/auth/me", headers=a).json()
    return a, b, UUID(str(me_a["tenant_id"])), UUID(str(tenant_b_id))


def test_tarif_tenant_b_tidak_terlihat_dan_tidak_dipakai_tenant_a(client):
    a, b, tenant_a, tenant_b = _two_tenants(client)

    for path, payload in [("pph21", _PPH21_B), ("bpjs", _BPJS_B)]:
        resp = client.post(f"/api/v1/rates/{path}", headers=b, json=payload)
        assert resp.status_code == 201, resp.text
    resp = client.post(
        "/api/v1/rates/bank-fees",
        headers=b,
        json={"bank_name": "Bank Contoh", "fee": 99_000, "is_mandiri_group": False},
    )
    assert resp.status_code == 200, resp.text

    # Daftar tenant A tidak memuat baris tenant B.
    for path in ("pph21", "bpjs"):
        listed = client.get(f"/api/v1/rates/{path}", headers=a).json()
        assert all(row["effective_from"] != "2026-02-01" for row in listed)
    fees = client.get("/api/v1/rates/bank-fees", headers=a).json()
    assert all(row["bank_name"] != "Bank Contoh" for row in fees)

    # Mesin hitung tenant A tetap memakai tarif global; tenant B memakai override-nya.
    db = client.testing_session()
    try:
        period = date(2026, 6, 1)
        with tenant_context(tenant_a):
            pph = _get_pph21_config(db, period)
            bpjs = _get_bpjs_config(db, period)
            assert pph is None or pph.tenant_id is None
            assert bpjs is None or bpjs.tenant_id is None
            assert get_bank_fee(db, "Bank Contoh") == 3500
        with tenant_context(tenant_b):
            assert _get_pph21_config(db, period).tenant_id == tenant_b
            assert _get_bpjs_config(db, period).tenant_id == tenant_b
            assert get_bank_fee(db, "Bank Contoh") == 99_000
        # Tanpa konteks tenant (job latar/seed) hanya tarif global.
        pph_global = _get_pph21_config(db, period)
        assert pph_global is None or pph_global.tenant_id is None
    finally:
        db.close()


def test_tenant_boleh_override_tanggal_yang_sama_dengan_tenant_lain(client):
    a, b, _, _ = _two_tenants(client)
    assert client.post("/api/v1/rates/pph21", headers=b, json=_PPH21_B).status_code == 201
    # Tanggal yang sama di tenant A bukan duplikat (beda pemilik)...
    assert client.post("/api/v1/rates/pph21", headers=a, json=_PPH21_B).status_code == 201
    # ...tapi dua kali di tenant yang sama tetap ditolak.
    assert client.post("/api/v1/rates/pph21", headers=a, json=_PPH21_B).status_code == 409
