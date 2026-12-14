"""Jalankan migrasi Alembic secara aman untuk container.

Logika:
- alembic_version sudah ada  -> `upgrade head` (jalur normal)
- DB berisi tabel tapi belum pernah di-stamp (dibuat via create_all lama),
  skemanya dicocokkan dulu dengan model:
    - lengkap                          -> `stamp head`
    - hanya kurang tenant_id di tabel  -> `stamp d0f6b2c4e5a7`, lalu `upgrade head`
      tarif                               membuat kolomnya
    - kurang yang lain                 -> berhenti (exit 1) tanpa mengubah apa pun;
      revisinya tidak bisa ditebak dengan aman
- DB kosong                  -> `upgrade head` biasa

Dipanggil entrypoint backend sebelum uvicorn agar setiap start memastikan
skema mutakhir tanpa pernah menabrak tabel yang sudah ada.
"""

from __future__ import annotations

import sys

from alembic import command
from alembic.config import Config
from app.core.config import get_settings
from sqlalchemy import Engine, create_engine, inspect

# Revisi terakhir sebelum e3a7c1d9b2f4 menambah tenant_id ke tabel tarif.
_SEBELUM_TARIF_TENANT = "d0f6b2c4e5a7"
_KOLOM_TARIF_TENANT = {
    f"{table}.tenant_id"
    for table in ("pph21_configs", "bpjs_configs", "billing_tax_configs", "bank_fee_configs")
}


def _skema_yang_kurang(engine: Engine) -> set[str]:
    """Tabel / `tabel.kolom` yang ada di model tapi tidak ada di database."""
    import app.main  # noqa: F401 -- mendaftarkan semua model ke Base.metadata
    from app.core.database import Base

    insp = inspect(engine)
    ada = set(insp.get_table_names())
    kurang: set[str] = set()
    for name, table in Base.metadata.tables.items():
        if name not in ada:
            kurang.add(name)
            continue
        kolom = {c["name"] for c in insp.get_columns(name)}
        kurang |= {f"{name}.{c.name}" for c in table.columns if c.name not in kolom}
    return kurang


def main() -> int:
    settings = get_settings()
    engine = create_engine(settings.effective_database_url)
    try:
        insp = inspect(engine)
        stamped = insp.has_table("alembic_version")
        has_data = insp.has_table("users")

        cfg = Config("alembic.ini")
        if not stamped and has_data:
            kurang = _skema_yang_kurang(engine)
            if not kurang:
                revision = "head"
            elif kurang == _KOLOM_TARIF_TENANT:
                revision = _SEBELUM_TARIF_TENANT
            else:
                print(
                    "[migrate] GAGAL: DB tanpa alembic_version dan skemanya tertinggal. "
                    "Tidak ada yang diubah. Yang kurang:\n  "
                    + "\n  ".join(sorted(kurang))
                    + "\nBackup dulu, tentukan revisi yang cocok dengan skema ini, jalankan "
                    "`alembic stamp <revisi>`, lalu start ulang.",
                    file=sys.stderr,
                    flush=True,
                )
                return 1
            print(f"[migrate] DB lama tanpa alembic_version -> stamp {revision}", flush=True)
            command.stamp(cfg, revision)
        command.upgrade(cfg, "head")
    finally:
        engine.dispose()
    return 0


if __name__ == "__main__":
    sys.exit(main())
