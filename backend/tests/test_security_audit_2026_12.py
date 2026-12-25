"""Regresi temuan audit keamanan 2026-12-14.

Satu tes per celah yang ditutup; detail celah ada di docstring/komentar
fungsi yang diperbaiki.
"""

from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

import pytest
from app.core.config import get_settings
from app.core.export_safe import safe_cell, safe_row
from app.core.tenancy import tenant_context
from app.modules.auth.service import ensure_tenant_user
from fastapi import HTTPException

from tests.conftest import _auth_header, _login_header, _platform_admin_header
from tests.test_apps import _provision_tenant, _seed_active_subscription
from tests.test_esign import (
    _employee_with_contract,
    _sandbox_settings,
    _send,
    _set_return_emails,
    _webhook_signature,
)
from tests.test_integrations import _configure_google


def _tenant_b(client, slug="audit-b"):
    platform = _platform_admin_header(client)
    tenant_b = _provision_tenant(client, platform, slug)
    tenant_b_id = tenant_b.get("id") or tenant_b.get("tenant", {}).get("id")
    _seed_active_subscription(client, tenant_b_id)
    b = _login_header(client, f"admin-{slug}@example.com", "rahasia-123")
    return platform, tenant_b_id, b


def test_state_oauth_tidak_bisa_dipakai_sebagai_bearer(client, monkeypatch):
    _configure_google(monkeypatch)
    headers = _auth_header(client)
    url = client.get("/api/v1/integrations/google/authorize", headers=headers).json()[
        "authorize_url"
    ]
    state = parse_qs(urlparse(url).query)["state"][0]
    resp = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {state}"})
    assert resp.status_code == 401


def test_callback_oauth_ditolak_tanpa_cookie_browser_pemulai(client, monkeypatch):
    _configure_google(monkeypatch)
    headers = _auth_header(client)
    url = client.get("/api/v1/integrations/google/authorize", headers=headers).json()[
        "authorize_url"
    ]
    state = parse_qs(urlparse(url).query)["state"][0]
    # Browser korban tidak punya cookie nonce milik penyerang.
    client.cookies.clear()
    with patch("app.modules.integrations.google_client.exchange_code_for_tokens") as exchange:
        resp = client.get(
            "/api/v1/integrations/google/callback",
            params={"code": "kode-korban", "state": state},
            follow_redirects=False,
        )
    assert resp.status_code == 400
    exchange.assert_not_called()


def test_email_beda_huruf_besar_tetap_dianggap_duplikat(client):
    a = _auth_header(client)
    resp = client.post(
        "/api/v1/auth/register",
        headers=a,
        json={
            "email": "Brian@Outsourcing.co.id",
            "full_name": "Duplikat",
            "password": "rahasia-123",
            "role": "hr",
        },
    )
    assert resp.status_code == 409
    # Login pemilik asli tetap jalan.
    _login_header(client, "brian@outsourcing.co.id", "rahasia-123")


def test_akun_tenant_lain_tidak_bisa_jadi_pewawancara_atau_pemilik_lead(client):
    a = _auth_header(client)
    _, _, b = _tenant_b(client)
    me_a = client.get("/api/v1/auth/me", headers=a).json()
    me_b = client.get("/api/v1/auth/me", headers=b).json()

    lead = client.post("/api/v1/leads", headers=a, json={"company_name": "Lead A"}).json()
    resp = client.patch(f"/api/v1/leads/{lead['id']}", headers=a, json={"owner_id": me_b["id"]})
    assert resp.status_code == 422
    ok = client.patch(f"/api/v1/leads/{lead['id']}", headers=a, json={"owner_id": me_a["id"]})
    assert ok.status_code == 200, ok.text

    db = client.testing_session()
    try:
        from uuid import UUID

        with tenant_context(UUID(str(me_a["tenant_id"]))):
            ensure_tenant_user(db, me_a["id"])
            with pytest.raises(HTTPException) as exc:
                ensure_tenant_user(db, me_b["id"])
            assert exc.value.status_code == 422
    finally:
        db.close()


def test_status_ttd_final_tidak_mundur_oleh_webhook_terlambat(client):
    headers = _auth_header(client)
    _set_return_emails(client, headers)
    contract_id = _employee_with_contract(client, headers)
    secret = "rahasia-webhook-test"
    settings = get_settings()
    with _sandbox_settings(), patch.object(settings, "esign_webhook_secret", secret):
        sent = _send(client, headers, contract_id, "Citra", "citra@example.com").json()
        doc = sent["provider_document_id"].encode()
        for vendor_status in (b"completed", b"declined"):
            body = b'{"document_token": "' + doc + b'", "status": "' + vendor_status + b'"}'
            resp = client.post(
                "/api/v1/esign/webhook",
                content=body,
                headers={
                    "Content-Type": "application/json",
                    "X-Esign-Signature": _webhook_signature(body, secret),
                },
            )
            assert resp.status_code == 200, resp.text
            assert resp.json()["status"] == "selesai"


def test_menangguhkan_tenant_mencabut_token_aktif(client):
    platform, tenant_b_id, b = _tenant_b(client, "audit-susp")
    assert client.get("/api/v1/auth/me", headers=b).status_code == 200
    resp = client.patch(
        f"/api/v1/platform/tenants/{tenant_b_id}", headers=platform, json={"status": "ditangguhkan"}
    )
    assert resp.status_code == 200, resp.text
    assert client.get("/api/v1/auth/me", headers=b).status_code == 401


def test_sel_ekspor_formula_dinetralkan():
    assert safe_cell('=HYPERLINK("http://x")') == '\'=HYPERLINK("http://x")'
    assert safe_cell("+62 812") == "'+62 812"
    assert safe_cell("@SUM(A1)") == "'@SUM(A1)"
    assert safe_cell("Budi") == "Budi"
    assert safe_row([-150_000, "Budi", None]) == [-150_000, "Budi", None]
