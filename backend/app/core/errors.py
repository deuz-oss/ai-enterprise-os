"""Penolakan yang bisa dijelaskan (audit 2026-11-11 §15 #2 "Why can't I?").

Penolakan aturan bisnis yang sering ditemui user diberi kode stabil di
header `X-Error-Code` (sudah diekspos CORS, lihat `main.py`). Frontend
memetakan kode itu ke penjelasan aturan + langkah berikutnya
(`frontend/src/lib/rejectionHelp.ts`). Pesan `detail` tetap sama, jadi
klien lama tidak berubah.
"""

from __future__ import annotations

from fastapi import HTTPException

PAYROLL_RUN_EXISTS = "payroll_run_exists"
INVOICE_NO_PAYROLL = "invoice_no_payroll"
INVOICE_PERIOD_EXISTS = "invoice_period_exists"
ACCOUNTING_PERIOD_CLOSED = "accounting_period_closed"
PR_REQUIRES_FINAL_RUN = "pr_requires_final_run"


def rejection(status_code: int, detail: str, code: str) -> HTTPException:
    return HTTPException(status_code=status_code, detail=detail, headers={"X-Error-Code": code})
