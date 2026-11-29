"""Triase impor absensi sebelum diterapkan (audit 2026-11-11 §15 #3).

Impor CSV fingerprint langsung menulis dan menimpa record yang ada. Triase
menjalankan parsing yang SAMA (`service.parse_import_text`) tanpa menulis,
lalu menandai baris yang mencurigakan: duplikat di file, jam mustahil,
karyawan tidak aktif atau di luar masa kerja, dan record yang akan
tertimpa (terutama absensi mobile/ESS). Semua temuan deterministik; AI
(bila dikonfigurasi) hanya merangkum temuan.
"""

from __future__ import annotations

from collections import Counter
from datetime import date, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.llm import ai_configured, chat_completion
from app.modules.attendance.models import AttendanceRecord, AttendanceSource, AttendanceStatus
from app.modules.attendance.service import PRESENT_STATUSES, parse_import_text

MAX_SHIFT_HOURS = 16
MAX_OVERTIME_HOURS = 8
MAX_ROWS_RETURNED = 500

# Kode temuan -> (tingkat, label singkat untuk UI).
ISSUE_LABELS: dict[str, tuple[str, str]] = {
    "error": ("error", "Baris gagal dibaca"),
    "duplicate_in_file": ("warning", "Duplikat di file"),
    "clock_out_before_in": ("warning", "Jam pulang sebelum jam masuk"),
    "shift_too_long": ("warning", f"Durasi kerja > {MAX_SHIFT_HOURS} jam"),
    "overtime_too_high": ("warning", f"Lembur > {MAX_OVERTIME_HOURS} jam sehari"),
    "overtime_exceeds_shift": ("warning", "Lembur melebihi jam kerja tercatat"),
    "present_without_clock": ("info", "Hadir tanpa jam masuk/pulang"),
    "absent_with_clock": ("warning", "Tidak hadir tetapi ada jam masuk/pulang"),
    "future_date": ("warning", "Tanggal di masa depan"),
    "inactive_employee": ("warning", "Karyawan tidak aktif"),
    "before_join": ("warning", "Sebelum tanggal masuk karyawan"),
    "after_resign": ("warning", "Setelah tanggal resign"),
    "overwrites_mobile": ("warning", "Menimpa absensi mobile/ESS"),
    "overwrites_existing": ("info", "Menimpa record yang sudah ada"),
}


def _issue(code: str, detail: str | None = None) -> dict[str, str]:
    severity, label = ISSUE_LABELS[code]
    return {"code": code, "severity": severity, "message": detail or label}


def triage_text(db: Session, text: str, *, today: date | None = None, with_ai: bool = True) -> dict:
    today = today or date.today()
    parsed, failed = parse_import_text(db, text)

    keys = Counter((p.employee.id, p.date) for p in parsed)
    existing: dict[tuple, AttendanceRecord] = {}
    if parsed:
        dates = [p.date for p in parsed]
        employee_ids = {p.employee.id for p in parsed}
        for rec in db.execute(
            select(AttendanceRecord).where(
                AttendanceRecord.employee_id.in_(employee_ids),
                AttendanceRecord.date >= min(dates),
                AttendanceRecord.date <= max(dates),
            )
        ).scalars():
            existing[(rec.employee_id, rec.date)] = rec

    rows: list[dict[str, Any]] = []
    for f in failed:
        rows.append(
            {
                "row": f.row,
                "employee_no": f.employee_no,
                "employee_name": None,
                "date": None,
                "action": "skip",
                "issues": [_issue("error", f.error)],
            }
        )

    for p in parsed:
        emp = p.employee
        issues: list[dict[str, str]] = []
        if keys[(emp.id, p.date)] > 1:
            issues.append(
                _issue(
                    "duplicate_in_file",
                    f"Ada {keys[(emp.id, p.date)]} baris untuk tanggal ini; baris terakhir menang.",
                )
            )
        hours = None
        if p.clock_in and p.clock_out:
            if p.clock_out <= p.clock_in:
                issues.append(_issue("clock_out_before_in"))
            else:
                hours = (p.clock_out - p.clock_in) / timedelta(hours=1)
                if hours > MAX_SHIFT_HOURS:
                    issues.append(_issue("shift_too_long", f"Durasi kerja {hours:.1f} jam."))
        if p.overtime > MAX_OVERTIME_HOURS:
            issues.append(_issue("overtime_too_high", f"Lembur {p.overtime} jam sehari."))
        if hours is not None and p.overtime > hours:
            issues.append(_issue("overtime_exceeds_shift"))
        present = p.status in PRESENT_STATUSES
        if present and not (p.clock_in or p.clock_out):
            issues.append(_issue("present_without_clock"))
        if not present and p.status != AttendanceStatus.libur and (p.clock_in or p.clock_out):
            issues.append(
                _issue("absent_with_clock", f"Status '{p.status.value}' tetapi ada jam tercatat.")
            )
        if p.date > today:
            issues.append(_issue("future_date"))
        if getattr(emp.status, "value", emp.status) != "aktif":
            issues.append(
                _issue(
                    "inactive_employee",
                    f"Status karyawan: {getattr(emp.status, 'value', emp.status)}.",
                )
            )
        if emp.join_date and p.date < emp.join_date:
            issues.append(_issue("before_join", f"Tanggal masuk {emp.join_date.isoformat()}."))
        if emp.resigned_at and p.date > emp.resigned_at:
            issues.append(_issue("after_resign", f"Resign {emp.resigned_at.isoformat()}."))
        old = existing.get((emp.id, p.date))
        if old is not None:
            if old.source in (AttendanceSource.mobile, AttendanceSource.ess):
                issues.append(
                    _issue(
                        "overwrites_mobile",
                        f"Record {old.source.value} ({old.status.value}) akan diganti data impor.",
                    )
                )
            else:
                issues.append(_issue("overwrites_existing"))
        rows.append(
            {
                "row": p.row,
                "employee_no": emp.employee_no,
                "employee_name": emp.full_name,
                "date": p.date.isoformat(),
                "action": "update" if old is not None else "insert",
                "issues": issues,
            }
        )

    # Baris duplikat kedua dst. menimpa baris sebelumnya di file yang sama.
    seen: set[tuple] = set()
    for p, r in zip(parsed, rows[len(failed) :], strict=True):
        key = (p.employee.id, p.date)
        if key in seen:
            r["action"] = "update"
        seen.add(key)

    rows.sort(key=lambda r: r["row"])
    flagged = [r for r in rows if r["issues"]]
    counts = Counter(i["code"] for r in rows for i in r["issues"])
    result: dict[str, Any] = {
        "total_rows": len(rows),
        "would_insert": sum(1 for r in rows if r["action"] == "insert"),
        "would_update": sum(1 for r in rows if r["action"] == "update"),
        "errors": sum(1 for r in rows if r["action"] == "skip"),
        "warnings": sum(1 for r in flagged if any(i["severity"] == "warning" for i in r["issues"])),
        "issue_counts": [
            {
                "code": code,
                "severity": ISSUE_LABELS[code][0],
                "label": ISSUE_LABELS[code][1],
                "count": n,
            }
            for code, n in counts.most_common()
        ],
        "rows": flagged[:MAX_ROWS_RETURNED],
        "rows_truncated": len(flagged) > MAX_ROWS_RETURNED,
        "summary": None,
        "summary_source": "none",
    }
    if with_ai and ai_configured() and counts:
        summary = _try_ai_summary(result)
        if summary:
            result["summary"] = summary
            result["summary_source"] = "ai"
    return result


def _try_ai_summary(result: dict) -> str | None:
    lines = [
        f"Total baris {result['total_rows']}: {result['would_insert']} baru, "
        f"{result['would_update']} menimpa, {result['errors']} gagal dibaca."
    ]
    for c in result["issue_counts"]:
        lines.append(f"[{c['severity']}] {c['label']}: {c['count']} baris")
    try:
        text = chat_completion(
            "Anda membantu staf HR perusahaan outsourcing Indonesia memeriksa file impor "
            "absensi mesin fingerprint sebelum diterapkan. Dalam 1-2 kalimat Bahasa "
            "Indonesia, sebutkan apa yang paling perlu dibereskan dulu. Hanya gunakan "
            "angka dari data; jangan menebak penyebab.",
            "\n".join(lines),
            json_mode=False,
            feature="attendance.import_triage",
        )
        return str(text).strip()[:800] or None
    except Exception:  # noqa: BLE001 - ringkasan AI opsional
        return None
