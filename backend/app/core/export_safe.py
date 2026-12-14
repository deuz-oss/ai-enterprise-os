"""Ekspor CSV/Excel yang aman dari formula injection.

Nama kandidat/karyawan bisa berasal dari formulir publik (job portal).
Excel/LibreOffice menjalankan sel teks yang diawali `=`, `+`, `-`, `@`,
tab, atau CR sebagai formula -- mis. nama `=HYPERLINK(...)` di ekspor
Saltab. Sel teks seperti itu diberi awalan `'` sehingga tampil apa adanya.
Angka (int/float/Decimal) tidak diubah.
"""

from __future__ import annotations

import csv
from collections.abc import Iterable
from typing import Any

_FORMULA_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def safe_cell(value: Any) -> Any:
    if isinstance(value, str) and value.startswith(_FORMULA_PREFIXES):
        return "'" + value
    return value


def safe_row(row: Iterable[Any]) -> list[Any]:
    return [safe_cell(v) for v in row]


class _SafeWriter:
    def __init__(self, writer: Any) -> None:
        self._writer = writer

    def writerow(self, row: Iterable[Any]) -> Any:
        return self._writer.writerow(safe_row(row))

    def writerows(self, rows: Iterable[Iterable[Any]]) -> None:
        for row in rows:
            self.writerow(row)


def safe_csv_writer(buffer: Any, **kwargs: Any) -> _SafeWriter:
    """Pengganti `csv.writer` yang menetralkan sel formula."""
    return _SafeWriter(csv.writer(buffer, **kwargs))
