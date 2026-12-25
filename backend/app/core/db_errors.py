"""Ubah penolakan database menjadi respons 4xx yang bisa ditindaklanjuti.

Validasi utama tetap di schema/service. Ini jaring pengaman untuk yang lolos:
dua request bersamaan yang menabrak UNIQUE, PATCH yang mengirim `null` ke kolom
wajib, teks lebih panjang dari kolom, angka di luar presisi, atau baris yang
masih dirujuk. Di PostgreSQL semuanya dulu berakhir sebagai 500 mentah.
Kesalahan database lain (koneksi, skema, izin) sengaja dibiarkan menjadi 500.
"""

from __future__ import annotations

import logging
import re

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import DataError, IntegrityError

logger = logging.getLogger(__name__)

_SQLITE_NOT_NULL = re.compile(r"NOT NULL constraint failed: \w+\.(\w+)")


def _integrity_response(exc: IntegrityError) -> tuple[int, str]:
    orig = exc.orig
    text = str(orig)
    state = getattr(orig, "sqlstate", None)
    if state == "23502" or "NOT NULL constraint failed" in text:
        match = _SQLITE_NOT_NULL.search(text)
        column = getattr(getattr(orig, "diag", None), "column_name", None) or (
            match.group(1) if match else None
        )
        return 422, f"Field '{column}' wajib diisi" if column else "Ada field wajib yang kosong"
    if state == "23505" or "UNIQUE constraint failed" in text:
        return 409, "Data yang sama sudah ada"
    if state == "23503" or "FOREIGN KEY constraint failed" in text:
        return 409, "Data yang dirujuk tidak ditemukan, atau data ini masih dipakai data lain"
    return 422, "Data ditolak karena melanggar aturan database"


def _data_response(exc: DataError) -> tuple[int, str]:
    state = getattr(exc.orig, "sqlstate", None)
    if state == "22001":
        return 422, "Salah satu isian terlalu panjang"
    if state == "22003":
        return 422, "Salah satu angka di luar batas yang diizinkan"
    return 422, "Salah satu isian tidak valid"


def register_db_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(IntegrityError)
    async def _integrity(request: Request, exc: IntegrityError) -> JSONResponse:
        status, detail = _integrity_response(exc)
        # Hanya jenis & lokasi: parameter query bisa berisi data pribadi.
        logger.warning("IntegrityError %s %s -> %s", request.method, request.url.path, status)
        return JSONResponse(status_code=status, content={"detail": detail})

    @app.exception_handler(DataError)
    async def _data(request: Request, exc: DataError) -> JSONResponse:
        status, detail = _data_response(exc)
        logger.warning("DataError %s %s -> %s", request.method, request.url.path, status)
        return JSONResponse(status_code=status, content={"detail": detail})
