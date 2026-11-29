"""Paginasi offset untuk list endpoint (audit 2026-11-11 §5 "Large datasets").

Pola yang sama dengan `/candidates`, `/employees`, `/payment-requests`:
respons tetap array polos, total dikirim di header `X-Total-Count`, jadi
konsumen lama tidak berubah. Default `limit` sengaja sama dengan batas atas
(`MAX_PAGE_LIMIT`): endpoint yang dulu tanpa batas tidak tiba-tiba memotong
data yang selama ini tampil utuh, tetapi kini terbatas, dan frontend bisa
tahu bila datanya terpotong.
"""

from __future__ import annotations

from typing import Any

from fastapi import Query, Response
from sqlalchemy import Select, func, or_, select
from sqlalchemy.orm import Session

MAX_PAGE_LIMIT = 1000


SEARCH_MAX_LEN = 100


def like_pattern(q: str) -> str:
    """Pola `ILIKE '%q%'` dengan `%`, `_` dan `\\` di-escape (pakai
    `escape="\\"`), supaya pencarian "50%" tidak mencocokkan semua baris."""
    escaped = q.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def search_term(q: str | None) -> str | None:
    """`q` yang sudah dirapikan; `None` bila kosong/spasi saja."""
    if q is None:
        return None
    q = q.strip()
    return q or None


def search_filter(q: str | None, *columns: Any) -> Any:
    """`col1 ILIKE pola OR col2 ILIKE pola ...`, atau `None` bila `q` kosong."""
    term = search_term(q)
    if term is None:
        return None
    pattern = like_pattern(term)
    return or_(*(col.ilike(pattern, escape="\\") for col in columns))


class PageParams:
    """Dependency `limit`/`offset` seragam."""

    def __init__(
        self,
        limit: int = Query(MAX_PAGE_LIMIT, ge=1, le=MAX_PAGE_LIMIT),
        offset: int = Query(0, ge=0),
    ) -> None:
        self.limit = limit
        self.offset = offset


def paginate(db: Session, stmt: Select[Any], limit: int, offset: int) -> tuple[list[Any], int]:
    """(baris halaman ini, total semua baris yang cocok filter)."""
    total = db.scalar(select(func.count()).select_from(stmt.order_by(None).subquery())) or 0
    rows = list(db.execute(stmt.limit(limit).offset(offset)).unique().scalars())
    return rows, total


def set_total(response: Response, total: int) -> None:
    response.headers["X-Total-Count"] = str(total)
