"""Pencocokan Blacklist sebagai blocking check (lanjutan Fase 29).

Dipisah dari `service.py` supaya modul lain (recruitment, talentpool, ai,
job_portal) bisa memakainya tanpa ikut menarik dependensi router/audit
modul blacklist -- modul ini HANYA bergantung pada model.

Aturan:
- Yang dihitung hanya entri berstatus `approved`. `pending`/`rejected`
  tidak berpengaruh (penanda reputasi tidak pernah final tanpa review).
  Model tidak punya kolom kedaluwarsa, jadi blacklist berlaku sampai ada
  mekanisme cabut (belum ada).
- Kandidat dianggap ter-blacklist bila `candidate_id`-nya punya entri
  approved, ATAU identitasnya (email/telepon/NIK, setelah dinormalisasi)
  sama dengan identitas kandidat yang ter-blacklist. Ini menutup celah
  pelamar portal yang membuat profil `Candidate` baru dengan email lain.
- Scoping tenant lewat filter otomatis `TenantMixin` -- query di sini
  sengaja TIDAK memakai opsi bypass apa pun. Pemanggil publik (job portal)
  wajib sudah `set_tenant(...)` sebelum memanggil `load_index`.

Kandidat yang sudah di-"lupakan" (hak hapus UU PDP) tidak lagi punya
email/telepon/NIK di profilnya. Untuk entri aktifnya, identitas itu
disimpan sebagai HMAC-SHA256 berkunci `SECRET_KEY` di `BlacklistEntry`
(`*_hash`, diisi `talentpool.forget_candidate`) dan dicocokkan di sini
dalam bentuk hash. Konsekuensi: mengganti `SECRET_KEY` memutus pencocokan
hash lama (pencocokan via `candidate_id` tetap jalan).

Daftar blacklist per tenant kecil, jadi pencocokan identitas dilakukan di
Python (satu query JOIN per request) dan tidak butuh kolom/index baru.
"""

from __future__ import annotations

import hashlib
import hmac
import re
from dataclasses import dataclass, field
from uuid import UUID

from app.core.config import get_settings
from app.modules.blacklist.models import BlacklistEntry, BlacklistStatus
from app.modules.recruitment.models import Candidate
from sqlalchemy import select
from sqlalchemy.orm import Session

BLACKLIST_BLOCK_DETAIL = (
    "Kandidat ini masuk daftar Blacklist (disetujui) dan tidak bisa diusulkan ke job order."
)

_NON_DIGIT = re.compile(r"\D")
# Nomor Indonesia terpendek yang masuk akal (mis. 0812345678 = 10 digit);
# di bawah 9 digit terlalu rawan bentrok antar-kandidat.
_MIN_PHONE_DIGITS = 9
_NIK_DIGITS = 16


def normalize_email(value: str | None) -> str | None:
    email = (value or "").strip().lower()
    return email or None


def normalize_phone(value: str | None) -> str | None:
    """`+62 812-3456-7890`, `62812...`, `0812...`, `812...` -> `0812...`."""
    digits = _NON_DIGIT.sub("", value or "")
    if digits.startswith("62"):
        digits = "0" + digits[2:]
    elif digits.startswith("8"):
        digits = "0" + digits
    return digits if len(digits) >= _MIN_PHONE_DIGITS else None


def normalize_nik(value: str | None) -> str | None:
    """NIK hanya dipakai bila tepat 16 digit; selain itu diabaikan."""
    digits = _NON_DIGIT.sub("", value or "")
    return digits if len(digits) == _NIK_DIGITS else None


# Versi + jenis identitas masuk ke pesan HMAC: hash NIK tidak pernah bisa
# tertukar dengan hash email/telepon, dan skema bisa diganti tanpa bentrok.
_HASH_DOMAIN = "aeos.blacklist.identity.v1"


def identity_hash(kind: str, normalized: str) -> str:
    """HMAC-SHA256 hex (64 karakter) dari identitas yang SUDAH dinormalisasi.

    Bukan SHA polos: ruang NIK/telepon kecil, hash tanpa kunci gampang
    di-brute-force kembali ke nilai aslinya."""
    key = get_settings().secret_key.encode()
    msg = f"{_HASH_DOMAIN}:{kind}:{normalized}".encode()
    return hmac.new(key, msg, hashlib.sha256).hexdigest()


def candidate_identity_hashes(candidate: Candidate) -> dict[str, str | None]:
    """Hash identitas kandidat (`None` bila field kosong/tidak valid) --
    disimpan ke `BlacklistEntry` sebelum profil kandidat dibersihkan."""
    email = normalize_email(candidate.email)
    phone = normalize_phone(candidate.phone)
    nik = normalize_nik(candidate.ktp_no)
    return {
        "email_hash": identity_hash("email", email) if email else None,
        "phone_hash": identity_hash("phone", phone) if phone else None,
        "nik_hash": identity_hash("nik", nik) if nik else None,
    }


@dataclass(frozen=True)
class BlacklistIndex:
    candidate_ids: frozenset[UUID] = field(default_factory=frozenset)
    emails: frozenset[str] = field(default_factory=frozenset)
    phones: frozenset[str] = field(default_factory=frozenset)
    niks: frozenset[str] = field(default_factory=frozenset)
    # Identitas kandidat ter-blacklist yang sudah dilupakan (hanya hash).
    email_hashes: frozenset[str] = field(default_factory=frozenset)
    phone_hashes: frozenset[str] = field(default_factory=frozenset)
    nik_hashes: frozenset[str] = field(default_factory=frozenset)

    def match_reasons(self, candidate: Candidate) -> list[str]:
        """Dasar kecocokan (`candidate_id`/`email`/`phone`/`nik`) -- untuk
        audit internal. List kosong = tidak ter-blacklist. Cocok lewat hash
        dilaporkan dengan nama yang sama (sumbernya tidak relevan bagi
        pemanggil)."""
        reasons: list[str] = []
        if candidate.id in self.candidate_ids:
            reasons.append("candidate_id")
        checks = (
            ("email", normalize_email(candidate.email), self.emails, self.email_hashes),
            ("phone", normalize_phone(candidate.phone), self.phones, self.phone_hashes),
            ("nik", normalize_nik(candidate.ktp_no), self.niks, self.nik_hashes),
        )
        for kind, value, plain, hashed in checks:
            if not value:
                continue
            if value in plain or (hashed and identity_hash(kind, value) in hashed):
                reasons.append(kind)
        return reasons

    def matches(self, candidate: Candidate) -> bool:
        return bool(self.match_reasons(candidate))


def load_index(db: Session) -> BlacklistIndex:
    """Satu query: kandidat (+ entrinya) yang punya entri approved di tenant aktif."""
    rows = db.execute(
        select(Candidate, BlacklistEntry)
        .join(BlacklistEntry, BlacklistEntry.candidate_id == Candidate.id)
        .where(BlacklistEntry.status == BlacklistStatus.approved)
    ).all()
    ids: set[UUID] = set()
    emails: set[str] = set()
    phones: set[str] = set()
    niks: set[str] = set()
    email_hashes: set[str] = set()
    phone_hashes: set[str] = set()
    nik_hashes: set[str] = set()
    for cand, entry in rows:
        ids.add(cand.id)
        if email := normalize_email(cand.email):
            emails.add(email)
        if phone := normalize_phone(cand.phone):
            phones.add(phone)
        if nik := normalize_nik(cand.ktp_no):
            niks.add(nik)
        if entry.email_hash:
            email_hashes.add(entry.email_hash)
        if entry.phone_hash:
            phone_hashes.add(entry.phone_hash)
        if entry.nik_hash:
            nik_hashes.add(entry.nik_hash)
    return BlacklistIndex(
        candidate_ids=frozenset(ids),
        emails=frozenset(emails),
        phones=frozenset(phones),
        niks=frozenset(niks),
        email_hashes=frozenset(email_hashes),
        phone_hashes=frozenset(phone_hashes),
        nik_hashes=frozenset(nik_hashes),
    )


def is_blacklisted(db: Session, candidate: Candidate) -> bool:
    return load_index(db).matches(candidate)


def blacklisted_ids(db: Session, candidates: list[Candidate]) -> set[UUID]:
    """ID kandidat (dari `candidates`) yang ter-blacklist -- untuk anotasi
    flag `is_blacklisted` di response daftar tanpa query per baris."""
    if not candidates:
        return set()
    index = load_index(db)
    return {c.id for c in candidates if index.matches(c)}
