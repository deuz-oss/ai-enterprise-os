"""Cakupan baris tarif: global (tenant_id NULL) + override milik tenant aktif.

Tabel tarif tidak memakai `TenantMixin` karena baris global harus tetap
terbaca oleh semua tenant. Sebagai gantinya setiap query tarif WAJIB lewat
helper di sini supaya tenant tidak pernah melihat atau memakai override
milik tenant lain.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import or_

from app.core.tenancy import get_tenant


def visible_clause(model: Any) -> Any:
    """Baris yang boleh dilihat/dipakai konteks saat ini.

    Tanpa konteks tenant (seed, platform admin, job latar) hanya baris global.
    """
    tenant_id = get_tenant()
    if tenant_id is None:
        return model.tenant_id.is_(None)
    return or_(model.tenant_id.is_(None), model.tenant_id == tenant_id)


def owner_clause(model: Any) -> Any:
    """Baris milik konteks saat ini saja (untuk cek duplikat & upsert)."""
    tenant_id = get_tenant()
    if tenant_id is None:
        return model.tenant_id.is_(None)
    return model.tenant_id == tenant_id


def tenant_first(model: Any) -> Any:
    """Urutan sekunder: pada tanggal efektif sama, override tenant menang."""
    return model.tenant_id.is_(None).asc()
