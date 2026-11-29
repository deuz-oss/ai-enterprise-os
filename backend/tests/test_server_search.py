"""Audit 2026-11-11 Phase 3: pencarian server-side (`q`) pada list yang
sudah dipaginasi, supaya pencarian tidak hanya menyaring halaman yang
kebetulan termuat di browser."""

import pytest
from app.core.pagination import like_pattern, search_filter, search_term

from tests.conftest import _auth_header
from tests.test_accounting import _entry_payload
from tests.test_pagination_audit_2026_11 import PAGED_ENDPOINTS


def test_like_pattern_meng_escape_wildcard():
    assert like_pattern("50%") == "%50\\%%"
    assert like_pattern("a_b") == "%a\\_b%"
    assert like_pattern("c:\\x") == "%c:\\\\x%"


def test_search_term_kosong_berarti_tanpa_filter():
    assert search_term(None) is None
    assert search_term("   ") is None
    assert search_term("  inv  ") == "inv"
    assert search_filter("  ", object()) is None


@pytest.mark.parametrize("path", PAGED_ENDPOINTS)
def test_q_diterima_dan_dibatasi_panjangnya(client, path):
    headers = _auth_header(client)
    sep = "&" if "?" in path else "?"
    # Query dengan join tetap valid walau tidak ada yang cocok.
    resp = client.get(f"{path}{sep}q=tidak-ada-yang-cocok", headers=headers)
    assert resp.status_code == 200, resp.text
    assert resp.json() == [] and resp.headers["X-Total-Count"] == "0"

    assert client.get(f"{path}{sep}q={'x' * 101}", headers=headers).status_code == 422


def test_jurnal_dicari_di_server_dengan_total_yang_benar(client):
    headers = _auth_header(client)
    for desc, ref in (
        ("Bayar sewa kantor Agustus", None),
        ("Diskon 50% klien A", None),
        ("Diskon 500 ribu klien B", None),
        ("Setoran tunai", "BANK-REF-77"),
    ):
        payload = _entry_payload(description=desc)
        if ref:
            payload["reference"] = ref
        assert (
            client.post("/api/v1/accounting/journal", headers=headers, json=payload).status_code
            == 201
        )

    def search(q: str, **params):
        resp = client.get("/api/v1/accounting/journal", headers=headers, params={"q": q, **params})
        assert resp.status_code == 200, resp.text
        return resp

    sewa = search("SEWA")  # tidak peka huruf besar/kecil
    assert [e["description"] for e in sewa.json()] == ["Bayar sewa kantor Agustus"]

    # `%` dicari sebagai karakter biasa, bukan wildcard.
    persen = search("50%")
    assert [e["description"] for e in persen.json()] == ["Diskon 50% klien A"]

    assert [e["description"] for e in search("bank-ref").json()] == ["Setoran tunai"]

    # Total dihitung sesudah filter, jadi paginasi + pencarian tetap konsisten.
    diskon = search("diskon", limit=1)
    assert diskon.headers["X-Total-Count"] == "2" and len(diskon.json()) == 1

    assert search("   ").headers["X-Total-Count"] == "4"


def test_invoice_dicari_dari_nama_klien_dan_nomor(client):
    from tests.test_finance import _seed_invoice

    headers = _auth_header(client)
    a_id = _seed_invoice(client, headers, name="PT Sinar Pagi")
    a_no = client.get(f"/api/v1/finance/invoices/{a_id}", headers=headers).json()["invoice_no"]

    def names(q: str) -> list[str]:
        resp = client.get("/api/v1/finance/invoices", headers=headers, params={"q": q})
        assert resp.status_code == 200, resp.text
        assert resp.headers["X-Total-Count"] == str(len(resp.json()))
        return [inv["invoice_no"] for inv in resp.json()]

    assert names("sinar") == [a_no]
    assert names(a_no) == [a_no]
    assert names("bulan malam") == []
    assert len(names("")) == 1
