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
from sqlalchemy import Select, func, select
from sqlalchemy.orm import Session

MAX_PAGE_LIMIT = 1000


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
