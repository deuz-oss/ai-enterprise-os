"""Batas input bersama untuk schema request (audit 2026-11-11 C11).

Kolom `String(n)` di PostgreSQL menolak nilai lebih panjang dengan error DB
(500), dan SQLite menerimanya diam-diam. Batas di schema membuat keduanya
sama: 422 yang terbaca. Tanggal tahun 0001 juga diterima dulu; rentang
1900-2100 cukup untuk kontrak, lahir, dan periode.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated

from pydantic import AfterValidator, StringConstraints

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
