"""Batas input bersama untuk schema request (audit 2026-11-11 C11).

Kolom `String(n)` di PostgreSQL menolak nilai lebih panjang dengan error DB
(500), dan SQLite menerimanya diam-diam. Batas di schema membuat keduanya
sama: 422 yang terbaca. Tanggal tahun 0001 juga diterima dulu; rentang
1900-2100 cukup untuk kontrak, lahir, dan periode.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from pydantic import AfterValidator, Field, StringConstraints

MIN_DATE = date(1900, 1, 1)
MAX_DATE = date(2100, 12, 31)


def _check_date(value: date | None) -> date | None:
    if value is not None and not (MIN_DATE <= value <= MAX_DATE):
        raise ValueError("Tanggal harus antara tahun 1900 dan 2100")
    return value


BoundedDate = Annotated[date, AfterValidator(_check_date)]


def _text(max_length: int, min_length: int = 0) -> StringConstraints:
    return StringConstraints(strip_whitespace=True, min_length=min_length, max_length=max_length)


# `str` dengan spasi tepi dibuang dan panjang dibatasi sesuai kolom `String(n)`.
Str50 = Annotated[str, _text(50)]
Str60 = Annotated[str, _text(60)]
Str200 = Annotated[str, _text(200)]
Str255 = Annotated[str, _text(255)]
Str500 = Annotated[str, _text(500)]
# Wajib diisi (bukan hanya spasi).
Name200 = Annotated[str, _text(200, min_length=1)]
Name255 = Annotated[str, _text(255, min_length=1)]


# ---------- Angka & kode bersama (audit 2026-12-25) ----------
# Tanpa batas ini tahun 99999 atau nominal 1e308 lolos validasi lalu gagal di
# `date()` atau di database.

MIN_YEAR, MAX_YEAR = 2000, 2100
# Nilai terbesar kolom Numeric(14, 2).
MAX_MONEY = 999_999_999_999.99

Year = Annotated[int, Field(ge=MIN_YEAR, le=MAX_YEAR)]
Month = Annotated[int, Field(ge=1, le=12)]
Money = Annotated[float, Field(ge=0, le=MAX_MONEY, allow_inf_nan=False)]
PositiveMoney = Annotated[float, Field(gt=0, le=MAX_MONEY, allow_inf_nan=False)]
# Tarif desimal: 0.11 = 11%.
Rate = Annotated[float, Field(ge=0, le=1, allow_inf_nan=False)]
# Warna dokumen; nilai lain membuat pembuatan PDF gagal.
HexColor = Annotated[str, Field(pattern=r"^#[0-9A-Fa-f]{6}$")]
CurrencyCode = Annotated[str, Field(pattern=r"^[A-Za-z]{3}$")]
