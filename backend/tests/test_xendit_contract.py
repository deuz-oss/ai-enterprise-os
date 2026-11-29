"""Tes kontrak adapter Xendit TANPA jaringan/akun (audit 2026-11-11 Phase 5).

Mengunci bentuk request yang dikirim adapter dan parsing webhook terhadap
dokumentasi publik Xendit yang dibaca 2026-11-29. Yang tidak bisa dipastikan
tanpa sandbox dicatat di docs/03-architecture/xendit-verifikasi-2026-11.md.
"""

from decimal import Decimal

import httpx
import pytest
from app.core.config import get_settings
from app.core.payment.base import extract_display, parse_xendit_style_webhook
from app.core.payment.xendit import XenditAdapter


class _Recorder:
    def __init__(self, responses: list[httpx.Response]):
        self.calls: list[dict] = []
        self._responses = responses

    def __call__(self, method, url, **kwargs):
        self.calls.append({"method": method, "url": url, **kwargs})
        return self._responses.pop(0)


def _resp(status: int, body) -> httpx.Response:
    return httpx.Response(status, json=body, request=httpx.Request("GET", "https://x"))


@pytest.fixture()
def adapter(monkeypatch):
    monkeypatch.setattr(get_settings(), "xendit_api_key", "xnd_development_dummy")
    return XenditAdapter()


def test_customer_baru_memakai_api_version_idempotency_dan_nama_maks_50(adapter, monkeypatch):
    rec = _Recorder([_resp(200, []), _resp(200, {"id": "cust-123"})])
    monkeypatch.setattr(httpx, "request", rec)

    result = adapter.ensure_customer(
        reference_id="tenant-abc", email="billing@contoh.co.id", name="  " + "PT " + "A" * 80
    )

    assert result.provider_customer_id == "cust-123"
    search, create = rec.calls
    assert search["method"] == "GET" and search["url"].endswith("/customers")
    assert search["params"] == {"reference_id": "tenant-abc"}
    assert search["headers"]["api-version"] == "2020-10-31"
    assert create["method"] == "POST"
    assert create["headers"] == {"api-version": "2020-10-31", "idempotency-key": "tenant-abc"}
    body = create["json"]
    assert body["type"] == "BUSINESS" and body["reference_id"] == "tenant-abc"
    assert len(body["business_detail"]["business_name"]) == 50
    assert body["business_detail"]["business_name"].startswith("PT A")
    assert create["auth"] == ("xnd_development_dummy", "")


@pytest.mark.parametrize(
    "search_body", [[{"id": "cust-9"}], {"data": [{"id": "cust-9"}]}], ids=["array", "data"]
)
def test_customer_yang_sudah_ada_dipakai_ulang_dua_bentuk_respons(
    adapter, monkeypatch, search_body
):
    rec = _Recorder([_resp(200, search_body)])
    monkeypatch.setattr(httpx, "request", rec)
    result = adapter.ensure_customer(reference_id="t", email=None, name="PT X")
    assert result.provider_customer_id == "cust-9"
    assert len(rec.calls) == 1


def test_charge_v2_payload_dan_id_v3_dibaca(adapter, monkeypatch):
    sent: dict = {}

    def fake_post(url, **kwargs):
        sent.update(url=url, **kwargs)
        return _resp(
            200,
            {"payment_request_id": "pr-v3-1", "status": "SUCCEEDED", "updated": "2026-11-29"},
        )

    monkeypatch.setattr(httpx, "post", fake_post)
    result = adapter.charge_saved_method(
        provider_payment_method_id="pm-1",
        customer_id="cust-1",
        amount=Decimal("100000.00"),
        reference_id="ref-1",
        idempotency_key="idem-1",
        description="Auto-reload",
    )
    assert sent["url"].endswith("/payment_requests")
    assert sent["json"]["amount"] == 100000 and sent["json"]["currency"] == "IDR"
    assert sent["headers"] == {"idempotency-key": "idem-1"}
    assert result.provider_charge_id == "pr-v3-1"
    assert result.status == "succeeded"


@pytest.mark.parametrize(
    ("event", "expected_type", "expected_status"),
    [
        ("payment.succeeded", "payment.succeeded", "succeeded"),
        ("payment.capture", "payment.succeeded", "succeeded"),
        ("payment.failure", "payment.failed", "failed"),
    ],
)
def test_webhook_payment_v2_dan_v3(event, expected_type, expected_status):
    status = "FAILED" if "fail" in event else "SUCCEEDED"
    ev = parse_xendit_style_webhook(
        {"webhook-id": "wh-1"},
        {"event": event, "data": {"payment_request_id": "pr-1", "status": status}},
    )
    assert ev.event_type == expected_type
    assert ev.status == expected_status
    assert ev.object_id == "pr-1"
    assert ev.dedup_key == "wh-1"


def test_webhook_payment_token_v3_dipetakan_ke_payment_method():
    ev = parse_xendit_style_webhook(
        {},
        {
            "event": "payment_token.activation",
            "data": {
                "id": "pt-1",
                "status": "ACTIVE",
                "channel_properties": {
                    "card_details": {
                        "masked_card_number": "5200****1005",
                        "expiry_month": "12",
                        "expiry_year": "2030",
                        "network": "MASTERCARD",
                    }
                },
            },
        },
    )
    assert ev.event_type == "payment_method.activated"
    assert ev.status == "active"
    assert ev.display.card_last4 == "1005"
    assert ev.display.card_brand == "MASTERCARD"
    assert ev.display.card_exp_year == 2030


def test_display_v2_tetap_terbaca():
    d = extract_display(
        {
            "card": {
                "card_information": {"masked_card_number": "411111XXXXXX1111", "network": "VISA"}
            }
        }
    )
    assert d.card_last4 == "1111" and d.card_brand == "VISA"
