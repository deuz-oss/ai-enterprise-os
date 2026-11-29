"""Audit 2026-11-11 Phase 3: list yang dulu tanpa batas kini ber-`limit`/
`offset` + header `X-Total-Count`, filter jurnal memakai rentang tanggal,
dan field klien dibatasi sesuai panjang kolomnya (C11)."""

import pytest

from tests.conftest import _auth_header
from tests.test_accounting import _entry_payload

PAGED_ENDPOINTS = [
    "/api/v1/accounting/journal",
    "/api/v1/finance/invoices",
    "/api/v1/attendance/records?year=2026&month=8",
    "/api/v1/recruitment/placements",
    "/api/v1/quotations",
    "/api/v1/agreements",
]


@pytest.mark.parametrize("path", PAGED_ENDPOINTS)
def test_list_mengirim_total_dan_menolak_limit_berlebih(client, path):
    headers = _auth_header(client)
    resp = client.get(path, headers=headers)
    assert resp.status_code == 200, resp.text
    assert int(resp.headers["X-Total-Count"]) == len(resp.json())

    sep = "&" if "?" in path else "?"
    assert client.get(f"{path}{sep}limit=50000", headers=headers).status_code == 422
    assert client.get(f"{path}{sep}offset=-1", headers=headers).status_code == 422


def test_jurnal_paginasi_dan_filter_rentang_bulan(client):
    headers = _auth_header(client)
    for day in ("2026-07-31", "2026-08-01", "2026-08-15", "2026-08-31", "2026-09-01"):
        resp = client.post(
            "/api/v1/accounting/journal", headers=headers, json=_entry_payload(entry_date=day)
        )
        assert resp.status_code == 201, resp.text

    aug = client.get("/api/v1/accounting/journal?year=2026&month=8", headers=headers)
    assert sorted(e["entry_date"] for e in aug.json()) == [
        "2026-08-01",
        "2026-08-15",
        "2026-08-31",
    ]
    assert aug.headers["X-Total-Count"] == "3"

    dec = client.get("/api/v1/accounting/journal?year=2025&month=12", headers=headers)
    assert dec.json() == [] and dec.headers["X-Total-Count"] == "0"

    page1 = client.get("/api/v1/accounting/journal?year=2026&limit=2", headers=headers)
    page2 = client.get("/api/v1/accounting/journal?year=2026&limit=2&offset=2", headers=headers)
    page3 = client.get("/api/v1/accounting/journal?year=2026&limit=2&offset=4", headers=headers)
    assert page1.headers["X-Total-Count"] == "5"
    ids = [e["id"] for p in (page1, page2, page3) for e in p.json()]
    assert len(ids) == 5 and len(set(ids)) == 5
    # Urutan terbaru dulu tetap berlaku lintas halaman.
    assert page1.json()[0]["entry_date"] == "2026-09-01"


def test_jurnal_bulan_tidak_valid_ditolak(client):
    headers = _auth_header(client)
    assert client.get("/api/v1/accounting/journal?month=13", headers=headers).status_code == 422


def test_klien_nama_terlalu_panjang_dan_tanggal_tahun_0001_ditolak(client):
    headers = _auth_header(client)
    too_long = client.post("/api/v1/clients", headers=headers, json={"name": "x" * 256})
    assert too_long.status_code == 422
    blank = client.post("/api/v1/clients", headers=headers, json={"name": "   "})
    assert blank.status_code == 422
    old = client.post(
        "/api/v1/clients",
        headers=headers,
        json={"name": "PT Lama", "contract_end": "0001-01-01"},
    )
    assert old.status_code == 422
    ok = client.post("/api/v1/clients", headers=headers, json={"name": "  PT Rapi  "})
    assert ok.status_code == 201, ok.text
    assert ok.json()["name"] == "PT Rapi"
