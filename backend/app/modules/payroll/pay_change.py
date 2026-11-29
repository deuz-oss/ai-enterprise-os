"""Tinjauan dampak perubahan gaji pokok (audit 2026-11-11 §15 #4).

Sebelum gaji pokok disimpan, tunjukkan efeknya ke BPJS (karyawan &
perusahaan), PPh 21 TER, potongan admin bank, dan take-home per bulan --
dihitung dengan mesin yang SAMA dengan `generate_slips`, jadi angkanya
cocok dengan slip berikutnya. Temuan dihitung deterministik; AI (bila
dikonfigurasi) hanya merangkum temuan menjadi satu-dua kalimat. Tidak
menyimpan apa pun.

Asumsi (ditampilkan ke pengguna): gaji penuh tanpa prorata, tanpa
tunjangan/lembur/potongan lain (itu parameter per run, bukan data
karyawan), BPJS dihitung (opt-in per run).
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.llm import ai_configured, chat_completion
from app.core.money import ZERO, format_rupiah, round_rupiah, to_decimal
from app.modules.hrd.models import Employee

LARGE_CHANGE_RATIO = Decimal("0.30")

ASSUMPTIONS = [
    "Gaji penuh satu bulan, tanpa prorata absensi.",
    "Tanpa tunjangan, lembur, dan potongan lain (diatur per run payroll).",
    "BPJS dihitung (di run payroll BPJS bisa dimatikan).",
    "Tarif BPJS & PPh 21 yang berlaku bulan ini.",
]


def _breakdown(db: Session, employee: Employee, base: Decimal, period: date) -> dict[str, Any]:
    from app.modules.bpjs.engine import compute_contribution
    from app.modules.payroll.tax import TaxProfile, compute_ter, ter_category
    from app.modules.rates.service import get_bank_fee

    base = round_rupiah(base)
    profile = TaxProfile.from_db(
        db,
        period,
        marital_status=(employee.marital_status.value if employee.marital_status else "tk"),
        dependents=employee.dependents or 0,
    )
    pph21 = compute_ter(base, profile)
    bpjs = compute_contribution(
        base, jkk_risk_category=employee.jkk_risk_category, db=db, effective_date=period
    )
    bank_fee = to_decimal(get_bank_fee(db, employee.bank_name or ""))
    bpjs_employee = to_decimal(bpjs.employee_total)
    bpjs_employer = to_decimal(bpjs.employer_total)
    take_home = base - pph21 - bpjs_employee - bank_fee
    return {
        "base_salary": base,
        "pph21": pph21,
        "ter_category": ter_category(profile),
        "pph21_rate": (pph21 / base) if base > 0 else ZERO,
        "bpjs_employee": bpjs_employee,
        "bpjs_employer": bpjs_employer,
        "bank_fee": bank_fee,
        "take_home": take_home,
        "employer_cost": base + bpjs_employer,
        "bpjs_kesehatan_capped": bpjs.salary_kesehatan < base,
        "bpjs_jp_capped": bpjs.salary_jp < base,
    }


def _pct(new: Decimal, old: Decimal) -> float | None:
    if old == 0:
        return None
    return float(((new - old) / abs(old) * 100).quantize(Decimal("0.1")))


def _pct_id(rate: Decimal) -> str:
    """0.0125 -> '1,25%' (koma desimal Indonesia)."""
    return f"{float(rate * 100):.2f}".replace(".", ",") + "%"


def _pending_slip_periods(db: Session, employee: Employee) -> list[str]:
    """Run yang BELUM final tapi sudah punya slip karyawan ini: slip itu tidak
    ikut berubah sampai dibuat ulang."""
    from app.modules.payroll.models import PayrollRun, PayrollRunStatus, Payslip

    rows = db.execute(
        select(PayrollRun.year, PayrollRun.month)
        .join(Payslip, Payslip.run_id == PayrollRun.id)
        .where(Payslip.employee_id == employee.id, PayrollRun.status != PayrollRunStatus.final)
        .distinct()
    ).all()
    return sorted(f"{m:02d}/{y}" for y, m in rows)


def salary_change_impact(
    db: Session, employee: Employee, new_base_salary: Any, *, with_ai: bool = True
) -> dict[str, Any]:
    period = date.today().replace(day=1)
    old_base = to_decimal(employee.base_salary)
    new_base = to_decimal(new_base_salary)
    before = _breakdown(db, employee, old_base, period)
    after = _breakdown(db, employee, new_base, period)

    findings: list[dict[str, str]] = []

    def add(severity: str, message: str) -> None:
        findings.append({"severity": severity, "message": message})

    base_pct = _pct(after["base_salary"], before["base_salary"])
    if before["base_salary"] > 0 and after["base_salary"] < before["base_salary"]:
        add(
            "warning",
            f"Gaji pokok TURUN {abs(base_pct or 0)}%. Pastikan ada dasar tertulis "
            "(addendum kontrak/kesepakatan); penurunan sepihak berisiko sengketa.",
        )
    elif base_pct is not None and abs(Decimal(str(base_pct))) >= LARGE_CHANGE_RATIO * 100:
        add("warning", f"Perubahan {base_pct:+}% dari gaji sekarang: cek kemungkinan salah ketik.")
    if after["base_salary"] == 0:
        add("warning", "Gaji pokok 0: slip berikutnya tidak punya penghasilan pokok.")

    if after["ter_category"] and after["pph21_rate"] != before["pph21_rate"]:
        add(
            "info",
            "Tarif efektif PPh 21 TER (kategori "
            f"{after['ter_category']}) berubah dari {_pct_id(before['pph21_rate'])} "
            f"ke {_pct_id(after['pph21_rate'])}.",
        )
    delta_take_home = after["take_home"] - before["take_home"]
    delta_base = after["base_salary"] - before["base_salary"]
    if delta_base > 0 and delta_take_home < delta_base:
        kept = (delta_take_home / delta_base * 100) if delta_base else ZERO
        add(
            "info",
            f"Dari kenaikan {format_rupiah(delta_base)}, karyawan menerima "
            f"{format_rupiah(delta_take_home)} ({float(kept):.0f}%); sisanya ke PPh 21 dan BPJS.",
        )
    if after["bpjs_kesehatan_capped"] and not before["bpjs_kesehatan_capped"]:
        add(
            "info",
            "Gaji baru melewati batas atas upah BPJS Kesehatan; iuran Kesehatan tidak naik lagi.",
        )
    if after["bpjs_jp_capped"] and not before["bpjs_jp_capped"]:
        add("info", "Gaji baru melewati batas atas upah Jaminan Pensiun; iuran JP tidak naik lagi.")
    if after["take_home"] < 0:
        add("warning", "Take-home negatif: potongan melebihi gaji pokok.")
    pending = _pending_slip_periods(db, employee)
    if pending:
        add(
            "warning",
            f"Sudah ada slip belum final untuk periode {', '.join(pending)}. Slip itu tetap "
            "memakai gaji lama sampai dihapus dan dibuat ulang.",
        )
    if employee.payroll_locked:
        add("info", "Payroll karyawan ini sedang dikunci: tidak ikut generate slip baru.")

    keys = [
        "base_salary",
        "pph21",
        "bpjs_employee",
        "bpjs_employer",
        "bank_fee",
        "take_home",
        "employer_cost",
    ]
    lines = [
        {
            "key": k,
            "before": float(before[k]),
            "after": float(after[k]),
            "delta": float(after[k] - before[k]),
        }
        for k in keys
    ]
    result: dict[str, Any] = {
        "employee_id": str(employee.id),
        "period": f"{period.month:02d}/{period.year}",
        "change_percent": base_pct,
        "lines": lines,
        "ter_category": after["ter_category"],
        "findings": findings,
        "assumptions": ASSUMPTIONS,
        "summary": None,
        "summary_source": "none",
    }
    if with_ai and ai_configured() and delta_base != 0:
        summary = _try_ai_summary(employee, result)
        if summary:
            result["summary"] = summary
            result["summary_source"] = "ai"
    return result


def _try_ai_summary(employee: Employee, result: dict[str, Any]) -> str | None:
    """Rangkum angka yang SUDAH dihitung; gagal apa pun -> tanpa ringkasan."""
    lines = [f"Karyawan: {employee.full_name}"]
    for line in result["lines"]:
        lines.append(f"{line['key']}: {line['before']:.0f} -> {line['after']:.0f}")
    for f in result["findings"]:
        lines.append(f"[{f['severity']}] {f['message']}")
    try:
        text = chat_completion(
            "Anda membantu staf HR perusahaan outsourcing Indonesia meninjau perubahan "
            "gaji pokok sebelum disimpan. Jelaskan dalam 1-2 kalimat Bahasa Indonesia "
            "dampaknya ke take-home dan biaya perusahaan, serta hal yang perlu dicek. "
            "Hanya gunakan angka dari data; jangan menebak alasan perubahan.",
            "\n".join(lines),
            json_mode=False,
            feature="hrd.salary_change_review",
        )
        return str(text).strip()[:800] or None
    except Exception:  # noqa: BLE001 - ringkasan AI opsional
        return None
