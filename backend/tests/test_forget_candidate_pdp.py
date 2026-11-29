"""Hak hapus subjek data (UU PDP) x Blacklist (PRD §15 #8).

- "Lupakan kandidat" mengosongkan SEMUA PII di profil, termasuk NIK,
  alamat, tanggal & tempat lahir, plus riwayat pengalaman.
- Kandidat tanpa entri blacklist aktif: tidak ada sisa identitas apa pun.
- Kandidat ber-entri aktif (disetujui/menunggu_review): hanya HMAC
  NIK/email/telepon yang tersimpan di entri, dan pendaftaran ulang dengan
  identitas yang sama tetap tertangkap blacklist.
- Entri menunggu_review yang ditolak setelah forget -> hash ikut dibuang.
"""

from app.modules.blacklist.matching import identity_hash
from app.modules.blacklist.models import BlacklistEntry
from app.modules.recruitment.models import FORGOTTEN_CANDIDATE_NAME, Candidate
from sqlalchemy import select

from tests.conftest import _auth_header
from tests.test_blacklist_enforcement import (
    BLOCK_DETAIL,
    _blacklist,
    _create_candidate,
    _create_client,
    _create_jo,
)

NIK = "3171012345678901"
PII = {
    "email": "Subjek@Example.com",
    "phone": "+62 812-3456-7890",
    "ktp_no": NIK,
    "address": "Jl. Mawar No. 1, Jakarta",
    "birthdate": "1995-04-12",
    "birthplace": "Bandung",
    "religion": "Islam",
    "gender": "L",
    "city": "Jakarta",
}


def _forget(client, headers, cand_id) -> dict:
    resp = client.post(f"/api/v1/talentpool/candidates/{cand_id}/forget", headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


def _db_candidate(client, cand_id) -> Candidate:
    from uuid import UUID

    db = client.testing_session()
    try:
        cand = db.get(Candidate, UUID(cand_id))
        assert cand is not None
        db.expunge(cand)
        return cand
    finally:
        db.close()


def _entries(client) -> list[BlacklistEntry]:
    db = client.testing_session()
    try:
        rows = list(db.execute(select(BlacklistEntry)).scalars())
        for r in rows:
            db.expunge(r)
        return rows
    finally:
        db.close()


def _placement(client, headers, cand_id, jo_id):
    return client.post(
        "/api/v1/recruitment/placements",
        headers=headers,
        json={"candidate_id": cand_id, "job_order_id": jo_id},
    )


def test_forget_menghapus_nik_alamat_tanggal_lahir(client):
    admin = _auth_header(client)
    cand_id = _create_candidate(client, admin, "Subjek Biasa", **PII)
    exp = client.post(
        f"/api/v1/recruitment/candidates/{cand_id}/experiences",
        headers=admin,
        json={"company": "PT Lama", "position": "Operator"},
    )
    assert exp.status_code in (200, 201), exp.text

    removed = _forget(client, admin, cand_id)
    assert removed["experiences"] == 1
    assert removed["blacklist_identity_kept"] == 0

    cand = _db_candidate(client, cand_id)
    assert cand.full_name == FORGOTTEN_CANDIDATE_NAME
    for field in (
        "email",
        "phone",
        "ktp_no",
        "address",
        "birthdate",
        "birthplace",
        "religion",
        "gender",
        "city",
    ):
        assert getattr(cand, field) is None, field
    left = client.get(f"/api/v1/recruitment/candidates/{cand_id}/experiences", headers=admin)
    assert left.status_code == 200 and left.json() == []


def test_forget_kandidat_blacklist_hanya_simpan_hash_dan_tetap_memblokir(client):
    admin = _auth_header(client)
    jo_id = _create_jo(client, admin, _create_client(client, admin))
    bad = _create_candidate(client, admin, "Bermasalah", **PII)
    _blacklist(client, admin, bad)

    removed = _forget(client, admin, bad)
    assert removed["blacklist_identity_kept"] == 1

    cand = _db_candidate(client, bad)
    assert cand.ktp_no is None and cand.email is None and cand.phone is None
    [entry] = _entries(client)
    assert entry.nik_hash == identity_hash("nik", NIK)
    assert entry.email_hash == identity_hash("email", "subjek@example.com")
    assert entry.phone_hash == identity_hash("phone", "081234567890")
    # Hash tidak memuat nilai asli.
    for h in (entry.nik_hash, entry.email_hash, entry.phone_hash):
        assert h is not None and len(h) == 64
        assert NIK not in h and "subjek" not in h

    # Pendaftaran ulang sebagai profil baru: masing-masing identitas saja cukup.
    for fields in (
        {"ktp_no": "3171 0123 4567 8901"},
        {"email": "  SUBJEK@example.com"},
        {"phone": "0812 3456 7890"},
    ):
        twin = _create_candidate(client, admin, "Profil Baru", **fields)
        resp = _placement(client, admin, twin, jo_id)
        assert resp.status_code == 422, (fields, resp.text)
        assert resp.json()["detail"] == BLOCK_DETAIL
        detail = client.get(f"/api/v1/recruitment/candidates/{twin}", headers=admin).json()
        assert detail["is_blacklisted"] is True

    # Orang lain tidak ikut tertangkap.
    other = _create_candidate(
        client, admin, "Orang Lain", ktp_no="3171012345678902", email="lain@example.com"
    )
    assert _placement(client, admin, other, jo_id).status_code in (200, 201)

    # Forget ulang (profil sudah kosong) tidak menghapus hash yang ada.
    _forget(client, admin, bad)
    [entry] = _entries(client)
    assert entry.nik_hash == identity_hash("nik", NIK)


def test_forget_saat_pending_lalu_disetujui_tetap_memblokir(client):
    admin = _auth_header(client)
    jo_id = _create_jo(client, admin, _create_client(client, admin))
    bad = _create_candidate(client, admin, "Pending", ktp_no=NIK)
    _blacklist(client, admin, bad, decision=None)
    _forget(client, admin, bad)

    [entry] = _entries(client)
    assert entry.nik_hash == identity_hash("nik", NIK)
    twin = _create_candidate(client, admin, "Profil Baru", ktp_no=NIK)
    # Belum disetujui -> belum memblokir.
    assert _placement(client, admin, twin, jo_id).status_code in (200, 201)

    rev = client.post(
        f"/api/v1/blacklist/entries/{entry.id}/review",
        headers=admin,
        json={"decision": "disetujui"},
    )
    assert rev.status_code == 200, rev.text
    twin2 = _create_candidate(client, admin, "Profil Baru 2", ktp_no=NIK)
    assert _placement(client, admin, twin2, jo_id).status_code == 422


def test_forget_saat_pending_lalu_ditolak_hash_dibuang(client):
    admin = _auth_header(client)
    bad = _create_candidate(client, admin, "Pending", ktp_no=NIK, email="p@example.com")
    _blacklist(client, admin, bad, decision=None)
    _forget(client, admin, bad)

    [entry] = _entries(client)
    assert entry.nik_hash is not None
    rev = client.post(
        f"/api/v1/blacklist/entries/{entry.id}/review",
        headers=admin,
        json={"decision": "ditolak"},
    )
    assert rev.status_code == 200, rev.text
    [entry] = _entries(client)
    assert entry.nik_hash is None and entry.email_hash is None and entry.phone_hash is None


def test_forget_kandidat_entri_ditolak_tidak_menyimpan_hash(client):
    admin = _auth_header(client)
    cand = _create_candidate(client, admin, "Ditolak", ktp_no=NIK)
    _blacklist(client, admin, cand, decision="ditolak")
    assert _forget(client, admin, cand)["blacklist_identity_kept"] == 0
    [entry] = _entries(client)
    assert entry.nik_hash is None and entry.email_hash is None and entry.phone_hash is None
