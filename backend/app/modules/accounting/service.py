"""Fase 10 — Accounting ala Accurate: COA dinamis, periode, memorial→posted,
mesin auto-journal idempoten, dan laporan berbasis akun DB.

Aturan arsitektur (PRD §8.2): modul lain TIDAK boleh menulis tabel jurnal
langsung — hanya melalui `post_auto_event`.
"""

from calendar import monthrange
from collections.abc import Sequence
from datetime import UTC, date, datetime
from decimal import ROUND_HALF_UP, Decimal
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core import errors
from app.core.database import parse_uuid
from app.core.money import ZERO, to_decimal
from app.core.pagination import paginate, search_filter
from app.modules.accounting.coa_template import DEFAULT_COA
from app.modules.accounting.models import (
    Account,
    AccountingPeriod,
    GroupType,
    JournalEntry,
    JournalEntryStatus,
    JournalLine,
    JournalRule,
)
from app.modules.accounting.schemas import (
    BalanceSheet,
    BalanceSheetSection,
    IncomeStatement,
    IncomeStatementRow,
    JournalEntryIn,
    TrialBalanceRow,
)

REVERSAL_EVENT_CODE = "journal_reversed"

BALANCE_GROUPS = ("aset_lancar", "aset_tetap", "liabilitas_pendek", "liabilitas_panjang", "ekuitas")
REVENUE_GROUPS = ("pendapatan", "pendapatan_lain")
EXPENSE_GROUPS = ("hpp", "beban_usaha", "beban_lain")


# ---------- Bagan akun ----------


def ensure_coa(db: Session, tenant_id) -> None:
    """Sync-upsert bagan akun + rules default untuk tenant (idempoten).

    Menambah akun/rule template yang belum ada — aman dipanggil ulang
    kapan pun, mis. saat template bertambah di rilis berikutnya.
    """
    from app.core.tenancy import get_tenant

    prev = get_tenant()
    set_tenant(tenant_id)
    try:
        existing_codes = set(
            db.execute(select(Account.code).where(Account.tenant_id == parse_uuid(str(tenant_id))))
            .scalars()
            .all()
        )
        new_accounts = [
            Account(
                code=code,
                name=name,
                group_type=GroupType(group),
                normal_balance=normal,
                is_cash_bank=cash,
                is_control_ar_ap=ar_ap,
            )
            for code, name, group, normal, cash, ar_ap in DEFAULT_COA
            if code not in existing_codes
        ]
        if new_accounts:
            db.add_all(new_accounts)

        existing_rules = set(
            db.execute(
                select(JournalRule.event_code).where(
                    JournalRule.tenant_id == parse_uuid(str(tenant_id))
                )
            )
            .scalars()
            .all()
        )
        new_rules = [
            JournalRule(
                tenant_id=parse_uuid(str(tenant_id)),
                event_code=event,
                debit_account_code=d,
                credit_account_code=c,
            )
            for event, d, c in _default_rules()
            if event not in existing_rules
        ]
        if new_rules:
            db.add_all(new_rules)
        db.commit()
    finally:
        set_tenant(prev)


def set_tenant(tenant_id) -> None:
    from app.core.tenancy import set_tenant as _set

    _set(parse_uuid(str(tenant_id)) if tenant_id else None)


def _default_rules():
    from app.modules.accounting.coa_template import DEFAULT_RULES

    return DEFAULT_RULES


def list_accounts(db: Session, include_inactive: bool = False):
    stmt = select(Account).order_by(Account.code)
    if not include_inactive:
        stmt = stmt.where(Account.is_active.is_(True))
    return list(db.execute(stmt).scalars())


def get_account_by_code(db: Session, code: str) -> Account | None:
    return db.execute(select(Account).where(Account.code == code)).scalar_one_or_none()


def _get_account_or_404(db: Session, account_id: str) -> Account:
    acc = db.get(Account, parse_uuid(account_id))
    if acc is None:
        raise HTTPException(status_code=404, detail="Akun tidak ditemukan")
    return acc


def create_account(db: Session, payload) -> Account:
    duplicate = get_account_by_code(db, payload.code)
    if duplicate is not None:
        raise HTTPException(status_code=409, detail="Kode akun sudah dipakai")
    account = Account(**payload.model_dump())
    db.add(account)
    db.commit()
    db.refresh(account)
    return account


def update_account(db: Session, account_id: str, payload) -> Account:
    account = _get_account_or_404(db, account_id)
    data = payload.model_dump(exclude_unset=True)
    for field, value in data.items():
        setattr(account, field, value)
    db.commit()
    db.refresh(account)
    return account


def delete_account(db: Session, account_id: str) -> None:
    account = _get_account_or_404(db, account_id)
    mutated = db.scalar(
        select(func.count(JournalLine.id)).where(JournalLine.account_id == account.id)
    )
    if mutated:
        raise HTTPException(
            status_code=409,
            detail="Akun sudah memiliki mutasi jurnal — nonaktifkan saja (jangan dihapus)",
        )
    db.delete(account)
    db.commit()


# ---------- Periode & tutup buku ----------


def assert_period_open(db: Session, entry_date: date) -> None:
    """Input backdate ke periode tertutup ditolak (PRD §8.5)."""
    closed = db.execute(
        select(AccountingPeriod).where(
            AccountingPeriod.year == entry_date.year,
            AccountingPeriod.month == entry_date.month,
        )
    ).scalar_one_or_none()
    if closed is not None:
        raise errors.rejection(
            422,
            f"Periode {entry_date.month}/{entry_date.year} sudah ditutup buku",
            errors.ACCOUNTING_PERIOD_CLOSED,
        )


def list_periods(db: Session) -> list[AccountingPeriod]:
    return list(
        db.execute(
            select(AccountingPeriod).order_by(
                AccountingPeriod.year.desc(), AccountingPeriod.month.desc()
            )
        ).scalars()
    )


def close_period(
    db: Session, user, year: int, month: int, note: str | None = None
) -> AccountingPeriod:
    memorial_count = db.scalar(
        select(func.count(JournalEntry.id)).where(
            func.extract("year", JournalEntry.entry_date) == year,
            func.extract("month", JournalEntry.entry_date) == month,
            JournalEntry.status == JournalEntryStatus.memorial,
        )
    )
    if memorial_count:
        raise HTTPException(
            status_code=422,
            detail=f"Masih ada {memorial_count} jurnal memorial pada periode ini — posting dulu",
        )
    period = db.execute(
        select(AccountingPeriod).where(
            AccountingPeriod.year == year, AccountingPeriod.month == month
        )
    ).scalar_one_or_none()
    if period is None:
        period = AccountingPeriod(year=year, month=month)
        db.add(period)
    period.closed_by_id = getattr(user, "id", None)
    period.closed_at = datetime.now(UTC)
    period.notes = (note or "").strip()[:500] or None
    db.commit()
    db.refresh(period)
    return period


def reopen_period(db: Session, user, year: int, month: int) -> None:
    period = db.execute(
        select(AccountingPeriod).where(
            AccountingPeriod.year == year, AccountingPeriod.month == month
        )
    ).scalar_one_or_none()
    if period is not None:
        db.delete(period)
        db.commit()
        from app.modules import audit

        audit.log_event(
            db,
            action="accounting.period_reopened",
            entity_type="accounting_period",
            detail={"period": f"{month}/{year}", "by": getattr(user, "email", "?")},
        )


# ---------- Jurnal umum ----------


def create_entry(db: Session, payload: JournalEntryIn) -> JournalEntry:
    entry_date = payload.entry_date or date.today()
    assert_period_open(db, entry_date)

    entry = JournalEntry(
        entry_date=entry_date,
        description=payload.description,
        reference=payload.reference,
        status=(
            JournalEntryStatus.memorial
            if payload.status == "memorial"
            else JournalEntryStatus.posted
        ),
        posted_at=datetime.now(UTC) if payload.status != "memorial" else None,
    )
    for line in payload.lines:
        account = get_account_by_code(db, line.account_code)
        if account is None or not account.is_active:
            raise HTTPException(
                status_code=422,
                detail=f"Kode akun tidak dikenal / tidak aktif: {line.account_code}",
            )
        entry.lines.append(
            JournalLine(
                account_code=line.account_code,
                account_id=account.id,
                debit=line.debit,
                credit=line.credit,
                client_dim_id=line.client_dim_id,
                memo=(line.memo or "")[:200] or None,
            )
        )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


def post_entry(db: Session, entry_id: str) -> JournalEntry:
    """Memorial → posted dengan validasi PRD §8.2."""
    entry = db.get(JournalEntry, parse_uuid(entry_id))
    if entry is None:
        raise HTTPException(status_code=404, detail="Jurnal tidak ditemukan")
    if entry.status == JournalEntryStatus.posted:
        raise HTTPException(status_code=409, detail="Jurnal sudah terposting")

    total_debit = sum(to_decimal(ln.debit) for ln in entry.lines)
    total_credit = sum(to_decimal(ln.credit) for ln in entry.lines)
    if total_debit != total_credit:
        raise HTTPException(
            status_code=422,
            detail=f"Tidak seimbang: debit {total_debit} != kredit {total_credit}",
        )
    assert_period_open(db, entry.entry_date)
    for line in entry.lines:
        acc = db.get(Account, line.account_id) if line.account_id else None
        if acc is None or not acc.is_active:
            raise HTTPException(
                status_code=422, detail="Ada baris dengan akun tidak aktif/tidak dikenal"
            )

    entry.status = JournalEntryStatus.posted
    entry.posted_at = datetime.now(UTC)
    db.commit()
    db.refresh(entry)
    return entry


def list_entries(
    db: Session,
    year: int | None = None,
    month: int | None = None,
    status=None,
    event_code: str | None = None,
) -> list[JournalEntry]:
    stmt = _entries_stmt(year, month, status, event_code)
    entries = list(db.execute(stmt).unique().scalars())
    _attach_reversal_info(db, entries)
    return entries


def list_entries_page(
    db: Session,
    year: int | None = None,
    month: int | None = None,
    status=None,
    event_code: str | None = None,
    q: str | None = None,
    *,
    limit: int,
    offset: int = 0,
) -> tuple[list[JournalEntry], int]:
    stmt = _entries_stmt(year, month, status, event_code)
    cond = search_filter(q, JournalEntry.description, JournalEntry.reference)
    if cond is not None:
        stmt = stmt.where(cond)
    entries, total = paginate(db, stmt, limit, offset)
    _attach_reversal_info(db, entries)
    return entries, total


def _entries_stmt(year: int | None, month: int | None, status, event_code: str | None):
    # Audit 2026-11-11 §13: filter tahun/bulan dulu `extract(...)` yang
    # membuat index `entry_date` tak terpakai; kini rentang tanggal.
    stmt = select(JournalEntry).order_by(JournalEntry.entry_date.desc(), JournalEntry.id)
    if year is not None:
        if month is not None:
            start = date(year, month, 1)
            end = date(year + (month == 12), month % 12 + 1, 1)
        else:
            start, end = date(year, 1, 1), date(year + 1, 1, 1)
        stmt = stmt.where(JournalEntry.entry_date >= start, JournalEntry.entry_date < end)
    elif month is not None:
        stmt = stmt.where(func.extract("month", JournalEntry.entry_date) == month)
    if status is not None:
        stmt = stmt.where(JournalEntry.status == status)
    if event_code is not None:
        stmt = stmt.where(JournalEntry.event_code == event_code)
    return stmt


def _attach_reversal_info(db: Session, entries: list[JournalEntry]) -> None:
    """Tempel `is_reversed`/`reversal_entry_id` (turunan, bukan kolom fisik)
    ke tiap entry — dihitung dari baris `event_code=journal_reversed` yang
    `source_ref_id`-nya menunjuk balik ke entry itu."""
    ids = [e.id for e in entries if e.status == JournalEntryStatus.posted]
    reversal_map: dict[UUID, UUID] = {}
    if ids:
        rows = db.execute(
            select(JournalEntry.source_ref_id, JournalEntry.id).where(
                JournalEntry.event_code == REVERSAL_EVENT_CODE,
                JournalEntry.source_ref_type == "journal_entry",
                JournalEntry.source_ref_id.in_(ids),
            )
        ).all()
        reversal_map = {src: rid for src, rid in rows if src is not None}
    for e in entries:
        e.reversal_entry_id = reversal_map.get(e.id)  # type: ignore[attr-defined]
        e.is_reversed = e.id in reversal_map  # type: ignore[attr-defined]


def reverse_entry(
    db: Session,
    user,
    entry_id: str,
    *,
    reversal_date: date | None = None,
    reason: str | None = None,
) -> JournalEntry:
    """Balik jurnal posted dengan entri lawan (debit<->kredit tiap baris,
    `client_dim_id` per baris dipertahankan apa adanya). Jurnal asli TIDAK
    diedit/dihapus — tetap posted selamanya sebagai catatan historis; yang
    berubah cuma efek bersihnya jadi nol sejak tanggal reversal.
    """
    original = db.get(JournalEntry, parse_uuid(entry_id))
    if original is None:
        raise HTTPException(status_code=404, detail="Jurnal tidak ditemukan")
    if original.status != JournalEntryStatus.posted:
        raise HTTPException(
            status_code=422, detail="Hanya jurnal berstatus posted yang bisa dibalik"
        )

    existing = (
        db.execute(
            select(JournalEntry).where(
                JournalEntry.event_code == REVERSAL_EVENT_CODE,
                JournalEntry.source_ref_type == "journal_entry",
                JournalEntry.source_ref_id == original.id,
            )
        )
        .unique()
        .scalar_one_or_none()
    )
    if existing is not None:
        raise HTTPException(status_code=409, detail="Jurnal ini sudah pernah dibalik")

    effective_date = reversal_date or date.today()
    assert_period_open(db, effective_date)

    entry = JournalEntry(
        entry_date=effective_date,
        description=(
            f"Pembalik jurnal {original.reference or str(original.id)[:8]}: {original.description}"
        )[:500],
        reference=reason,
        status=JournalEntryStatus.posted,
        posted_at=datetime.now(UTC),
        event_code=REVERSAL_EVENT_CODE,
        source_ref_type="journal_entry",
        source_ref_id=original.id,
    )
    for line in original.lines:
        entry.lines.append(
            JournalLine(
                account_code=line.account_code,
                account_id=line.account_id,
                debit=line.credit,
                credit=line.debit,
                client_dim_id=line.client_dim_id,
                memo=(f"Reversal: {line.memo}"[:200] if line.memo else None),
            )
        )
    db.add(entry)
    unmatched_lines = _unmatch_statement_lines_of(db, original.id)
    db.commit()
    db.refresh(entry)

    from app.modules import audit

    audit.log_event(
        db,
        action="accounting.journal_reversed",
        entity_type="journal_entry",
        entity_id=original.id,
        detail={
            "reversal_entry_id": str(entry.id),
            "reason": reason,
            # Baris rekening koran yang dilepas karena pasangannya dibalik.
            "unmatched_statement_lines": unmatched_lines,
            "by": getattr(user, "email", "?"),
        },
    )
    entry.is_reversed = False  # type: ignore[attr-defined]
    entry.reversal_entry_id = None  # type: ignore[attr-defined]
    return entry


def _unmatch_statement_lines_of(db: Session, journal_id: UUID) -> list[str]:
    """Jurnal yang dibalik bukan lagi mutasi kas nyata: baris rekening koran
    yang tercocok ke jurnal itu (langsung, atau lewat transaksi kas-bank
    pemilik jurnal) dikembalikan ke "belum cocok" untuk dicocokkan ulang."""
    from app.modules.accounting.models import (
        BankStatementLine,
        BankTransaction,
        StatementLineStatus,
    )

    txs = list(
        db.execute(
            select(BankTransaction).where(BankTransaction.journal_entry_id == journal_id)
        ).scalars()
    )
    tx_ids = [tx.id for tx in txs]
    for tx in txs:
        # Tidak ada lagi mutasi rekening koran yang berpasangan dengan transaksi ini.
        tx.reconciled_at = None
    lines = db.execute(
        select(BankStatementLine).where(
            (BankStatementLine.matched_journal_id == journal_id)
            | (BankStatementLine.matched_tx_id.in_(tx_ids))
        )
    ).scalars()
    unmatched: list[str] = []
    for line in lines:
        unmatched.append(str(line.id))
        line.status = StatementLineStatus.unmatched
        line.matched_journal_id = None
        line.matched_tx_id = None
        line.confirmed_by_id = None
        line.confirmed_at = None
        line.match_score = 0
        line.match_reason = "Jurnal pasangannya dibalik -- cocokkan ulang"
    return unmatched


def delete_memorial_entry(db: Session, entry_id: str) -> None:
    """Hapus jurnal draft (memorial) yang batal/salah. Jurnal posted TIDAK
    bisa dihapus lewat sini — pakai `reverse_entry()` supaya jejak historis
    tetap ada."""
    entry = db.get(JournalEntry, parse_uuid(entry_id))
    if entry is None:
        raise HTTPException(status_code=404, detail="Jurnal tidak ditemukan")
    if entry.status != JournalEntryStatus.memorial:
        raise HTTPException(
            status_code=422,
            detail="Hanya jurnal berstatus memorial (draft) yang bisa dihapus — "
            "jurnal posted pakai reversal",
        )

    from app.modules import audit

    audit.log_event(
        db,
        action="accounting.journal_memorial_deleted",
        entity_type="journal_entry",
        entity_id=entry.id,
        detail={"description": entry.description, "line_count": len(entry.lines)},
    )
    db.delete(entry)
    db.commit()


# ---------- Mesin auto-journal (PRD §8.3) ----------


_CENT = Decimal("0.01")


def _to_cents(value: Any) -> Decimal:
    """Nilai baris jurnal -> Decimal 2 desimal (setengah ke atas)."""
    return to_decimal(value).quantize(_CENT, rounding=ROUND_HALF_UP)


def post_auto_event(
    db: Session,
    *,
    tenant_id,
    event_code: str,
    source_ref_type: str,
    source_ref_id,
    entry_date: date,
    description: str,
    lines: Sequence[tuple[str, Any, Any]],  # (account_code, debit, credit) -- Decimal/int/float
    client_dim_id=None,
    reference: str | None = None,
) -> JournalEntry | None:
    """Idempoten: satu dokumen sumber → tepat satu jurnal per event.

    - Event harus punya rule aktif (journal_rules).
    - Periode tujuan wajib open; bila ditutup → event dilewati (log) agar
      operasi bisnis tidak gagal, konsisten prinsip "input backdate ditolak".
    """
    rule = db.execute(
        select(JournalRule).where(JournalRule.event_code == event_code)
    ).scalar_one_or_none()
    if rule is not None and not rule.is_active:
        return None

    duplicate = (
        db.execute(
            select(JournalEntry).where(
                JournalEntry.event_code == event_code,
                JournalEntry.source_ref_type == source_ref_type,
                JournalEntry.source_ref_id == parse_uuid(source_ref_id),
            )
        )
        .unique()
        .scalar_one_or_none()
    )
    if duplicate is not None:
        return duplicate

    try:
        assert_period_open(db, entry_date)
    except HTTPException as exc:
        import logging

        logging.getLogger(__name__).warning("Auto-journal %s dilewati: %s", event_code, exc.detail)
        return None

    # Jurnal otomatis langsung berstatus posted (tanpa lewat post_entry), jadi
    # validasi keseimbangan wajib di sini juga -- dulu invoice ber-PPh 23
    # terposting timpang tanpa ada yang menolak.
    # Normalisasi ke Decimal sen (kolom Numeric(14,2)) SEBELUM cek seimbang:
    # nilai float hasil penjumlahan bisa membawa sisa biner (…0000001) yang
    # membuat jurnal ditolak walau secara rupiah seimbang.
    lines = [(code, _to_cents(d), _to_cents(c)) for code, d, c in lines]
    total_debit = sum((d for _, d, _ in lines), ZERO)
    total_credit = sum((c for _, _, c in lines), ZERO)
    if total_debit != total_credit:
        import logging

        logging.getLogger(__name__).error(
            "Auto-journal %s ditolak: debit %s != kredit %s", event_code, total_debit, total_credit
        )
        return None

    entry = JournalEntry(
        entry_date=entry_date,
        description=description,
        reference=reference,
        status=JournalEntryStatus.posted,
        posted_at=datetime.now(UTC),
        event_code=event_code,
        source_ref_type=source_ref_type,
        source_ref_id=parse_uuid(source_ref_id),
    )
    if tenant_id is not None and any(get_account_by_code(db, c) is None for c, _, _ in lines):
        # Akun template baru (mis. 1-1350) belum ada di tenant lama: ensure_coa
        # hanya jalan saat provisioning, jadi lengkapi di sini secara malas.
        ensure_coa(db, tenant_id)
    for code, debit, credit in lines:
        account = get_account_by_code(db, code)
        entry.lines.append(
            JournalLine(
                account_code=code,
                account_id=account.id if account else None,
                debit=debit,
                credit=credit,
                client_dim_id=client_dim_id,
                memo=(description or "")[:200] or None,
            )
        )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return entry


# ---------- Laporan (hanya jurnal posted) ----------


def _posted_totals(
    db: Session, until: date, start: date | None = None
) -> dict[str, tuple[float, float]]:
    """Total debit/kredit per kode akun dari jurnal POSTED.

    `until`/`start` harus objek date (bukan str) -- Postgres menolak
    perbandingan date <= character varying (SQLite lolos, tidak
    menegakkan tipe kolom).
    """
    join_cond = [
        JournalLine.entry_id == JournalEntry.id,
        JournalEntry.status == JournalEntryStatus.posted,
        JournalEntry.entry_date <= until,
    ]
    if start is not None:
        join_cond.append(JournalEntry.entry_date >= start)
    effective_code = func.coalesce(Account.code, JournalLine.account_code)
    stmt = (
        select(
            effective_code,
            func.coalesce(func.sum(JournalLine.debit), 0),
            func.coalesce(func.sum(JournalLine.credit), 0),
        )
        .join(JournalEntry, JournalLine.entry_id == JournalEntry.id)
        .outerjoin(Account, JournalLine.account_id == Account.id)
        .where(*join_cond)
        .group_by(effective_code)
    )
    totals: dict[str, tuple[float, float]] = {}
    for code, debit, credit in db.execute(stmt).all():
        totals[code] = (float(debit), float(credit))
    return totals


def _coa_maps(
    db: Session,
) -> tuple[dict[str, Any], dict[str, str]]:
    accounts = list_accounts(db, include_inactive=True)
    by_code: dict[str, Any] = {a.code: a for a in accounts}
    group_of = {a.code: a.group_type.value for a in accounts}
    return by_code, group_of


def _ensure_legacy_codes(totals: dict[str, tuple[float, float]], by_code: dict[str, Any]):
    for code in totals:
        by_code.setdefault(code, _LegacyShim(code))


class _LegacyShim:
    """Jembatan untuk baris legacy tanpa padanan COA (tidak seharusnya terjadi)."""

    def __init__(self, code: str):
        self.code = code
        self.name = f"Akun {code}"
        self.group_type = GroupType.aset_lancar
        self.normal_balance = "debit"


def trial_balance(db: Session, year: int) -> list[TrialBalanceRow]:
    end = date(year, 12, 31)
    totals = _posted_totals(db, end)
    by_code, group_of = _coa_maps(db)
    _ensure_legacy_codes(totals, by_code)
    rows = []
    for code in sorted(set(by_code) | set(totals)):
        account = by_code.get(code) or _LegacyShim(code)
        debit, credit = totals.get(code, (0.0, 0.0))
        rows.append(
            TrialBalanceRow(
                account_code=code,
                account_name=account.name,
                category=group_of.get(
                    code,
                    account.group_type.value if hasattr(account, "group_type") else "aset_lancar",
                ),
                total_debit=debit,
                total_credit=credit,
            )
        )
    return rows


def ledger(db: Session, account_code: str, year: int):
    account = get_account_by_code(db, account_code)
    if account is not None:
        name = account.name
        group = account.group_type.value
        normal_debit = account.normal_balance == "debit"
    else:
        # Fallback legacy statik agar endpoint lama tetap hidup.
        from app.modules.accounting.accounts import get_account as legacy_get

        legacy = legacy_get(account_code)
        if legacy is None:
            raise HTTPException(status_code=404, detail="Kode akun tidak dikenal")
        name = legacy.name
        group = legacy.category
        normal_debit = group in ("aset", "beban")

    start = date(year, 1, 1)
    end = date(year, 12, 31)
    stmt = (
        select(JournalLine, JournalEntry)
        .join(JournalEntry, JournalLine.entry_id == JournalEntry.id)
        .join(Account, JournalLine.account_id == Account.id, isouter=True)
        .where(
            func.coalesce(Account.code, JournalLine.account_code) == account_code,
            JournalEntry.entry_date >= start,
            JournalEntry.entry_date <= end,
            JournalEntry.status == JournalEntryStatus.posted,
        )
        .order_by(JournalEntry.entry_date, JournalEntry.created_at)
    )
    lines = []
    opening = 0.0
    if group in BALANCE_GROUPS:
        # Akun neraca membawa saldo tahun sebelumnya; akun laba rugi mulai 0.
        debit, credit = _posted_totals(db, date(year - 1, 12, 31)).get(account_code, (0.0, 0.0))
        opening = round(debit - credit if normal_debit else credit - debit, 2)
    balance = opening
    for line, entry in db.execute(stmt).unique().all():
        delta = (
            float(line.debit) - float(line.credit)
            if normal_debit
            else float(line.credit) - float(line.debit)
        )
        balance += delta
        lines.append(
            {
                "entry_id": str(entry.id),
                "entry_date": entry.entry_date.isoformat(),
                "description": entry.description,
                "reference": entry.reference,
                "debit": float(line.debit),
                "credit": float(line.credit),
                "balance": round(balance, 2),
            }
        )
    return {
        "account": account_code,
        "account_name": name,
        "year": year,
        "opening_balance": opening,
        "lines": lines,
    }


def income_statement(
    db: Session, year: int, month: int | None = None, client_dim_id: str | None = None
) -> IncomeStatement:
    end_day = 31 if month is None else monthrange(year, month)[1]
    end = date(year, month or 12, end_day)
    start = date(year, 1, 1) if month is None else date(year, month, 1)
    totals = _posted_totals(db, end, start=start)
    by_code, group_of = _coa_maps(db)
    _ensure_legacy_codes(totals, by_code)

    revenues: list[IncomeStatementRow] = []
    expenses: list[IncomeStatementRow] = []
    for code in sorted(totals):
        group = group_of.get(code)
        if group is None:
            shim = _LegacyShim(code)
            group = shim.group_type.value
        debit, credit = totals[code]
        amount = credit - debit if group in REVENUE_GROUPS else debit - credit
        if round(amount, 2) == 0:
            continue
        row = IncomeStatementRow(
            account_code=code,
            account_name=(by_code[code].name if code in by_code else f"Akun {code}"),
            amount=round(amount, 2),
        )
        if group in REVENUE_GROUPS:
            revenues.append(row)
        elif group in EXPENSE_GROUPS:
            expenses.append(row)
    total_revenue = round(sum(r.amount for r in revenues), 2)
    total_expense = round(sum(r.amount for r in expenses), 2)
    return IncomeStatement(
        year=year,
        revenues=revenues,
        expenses=expenses,
        total_revenue=total_revenue,
        total_expense=total_expense,
        net_income=round(total_revenue - total_expense, 2),
    )


def balance_sheet(db: Session, as_of: date) -> BalanceSheet:
    as_of_date = as_of
    totals = _posted_totals(db, as_of_date)
    by_code, group_of = _coa_maps(db)
    _ensure_legacy_codes(totals, by_code)

    def section(groups: tuple[str, ...], sign: str) -> BalanceSheetSection:
        rows = []
        total = 0.0
        for code in sorted(totals):
            group = group_of.get(code)
            if group not in groups:
                continue
            debit, credit = totals[code]
            amount = round(debit - credit, 2) if sign == "debit" else round(credit - debit, 2)
            rows.append(
                IncomeStatementRow(
                    account_code=code,
                    account_name=(by_code[code].name if code in by_code else f"Akun {code}"),
                    amount=amount,
                )
            )
            total += amount
        return BalanceSheetSection(rows=rows, total=round(total, 2))

    assets = section(("aset_lancar", "aset_tetap"), "debit")
    liabilities = section(("liabilitas_pendek", "liabilitas_panjang"), "kredit")
    equity = section(("ekuitas",), "kredit")

    net = 0.0
    for code, (debit, credit) in totals.items():
        group = group_of.get(code)
        if group in REVENUE_GROUPS:
            net += credit - debit
        elif group in EXPENSE_GROUPS:
            net -= debit - credit
    net_income = round(net, 2)
    equity.total = round(equity.total + net_income, 2)

    return BalanceSheet(
        as_of=as_of_date,
        assets=assets,
        liabilities=liabilities,
        equity=equity,
        net_income=net_income,
    )


def profit_by_client(db: Session, year: int, month: int | None = None) -> list[dict]:
    """Laba rugi per kontrak klien dari dimensi baris jurnal (PRD §8.6)."""
    from app.modules.clients.models import Client

    # date (bukan f-string): entry_date kolom Date -- Postgres menolak
    # perbandingan date >= character varying (SQLite lolos, tidak
    # menegakkan tipe kolom).
    end_day = 31 if month is None else monthrange(year, month)[1]
    start = date(year, 1, 1) if month is None else date(year, month, 1)
    end = date(year, month or 12, end_day)

    stmt = (
        select(
            JournalLine.client_dim_id,
            Client.name,
            Account.group_type,
            func.coalesce(func.sum(JournalLine.debit), 0),
            func.coalesce(func.sum(JournalLine.credit), 0),
        )
        .join(JournalEntry, JournalLine.entry_id == JournalEntry.id)
        .join(Account, JournalLine.account_id == Account.id)
        .join(Client, JournalLine.client_dim_id == Client.id)
        .where(
            JournalEntry.status == JournalEntryStatus.posted,
            JournalEntry.entry_date >= start,
            JournalEntry.entry_date <= end,
            JournalLine.client_dim_id.is_not(None),
        )
        .group_by(JournalLine.client_dim_id, Client.name, Account.group_type)
    )
    agg: dict[str, dict] = {}
    for _cid, client_name, group, debit, credit in db.execute(stmt).all():
        bucket = agg.setdefault(client_name, {"revenue": 0.0, "expense": 0.0})
        gv = group.value
        if gv in REVENUE_GROUPS:
            bucket["revenue"] += float(credit) - float(debit)
        elif gv in EXPENSE_GROUPS:
            bucket["expense"] += float(debit) - float(credit)
    result = []
    for client_name, b in sorted(agg.items()):
        revenue = round(b["revenue"], 2)
        expense = round(b["expense"], 2)
        result.append(
            {
                "client": client_name,
                "revenue": revenue,
                "expense": expense,
                "margin": round(revenue - expense, 2),
            }
        )
    return result
