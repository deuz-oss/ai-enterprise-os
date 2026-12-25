"""Nomor urut berawalan (`EMP-0001`, `CAND-00001`).

`COUNT(*) + 1` mengulang nomor begitu satu baris dihapus: pembuatan berikutnya
gagal 409 selamanya (kolom unik) atau diam-diam ganda (kolom tanpa unik).
"""

from __future__ import annotations

import re
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session


def next_code(db: Session, column: Any, prefix: str, width: int) -> str:
    """Kode berikutnya = urutan tertinggi yang pernah dipakai + 1."""
    pattern = re.compile(rf"{re.escape(prefix)}(\d{{1,9}})")
    used = (
        int(m.group(1))
        for code in db.scalars(select(column).where(column.like(f"{prefix}%")))
        if (m := pattern.fullmatch(code))
    )
    return f"{prefix}{max(used, default=0) + 1:0{width}d}"
