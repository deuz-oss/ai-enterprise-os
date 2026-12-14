"""Migrasi f4b8d2a6c1e9: tarif seed lama yang keliru diganti, tarif ubahan
pengguna tidak tersentuh, dan downgrade mengembalikannya."""

import importlib.util
import json
from pathlib import Path

from alembic import command
from sqlalchemy import create_engine, text

from tests.test_migrations import BACKEND_DIR, _alembic_config, _sqlite_url

_spec = importlib.util.spec_from_file_location(
    "mig_ter_jkk",
    BACKEND_DIR / "alembic" / "versions" / "f4b8d2a6c1e9_koreksi_tarif_ter_jkk.py",
)
assert _spec and _spec.loader
mig = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mig)

_SEED_PPH21 = "00000000-0000-0000-0000-000000000001"
_SEED_BPJS = "00000000-0000-0000-0000-000000000002"


def _row(conn, table: str, row_id: str, cols: str) -> dict:
    res = conn.execute(text(f"SELECT {cols} FROM {table} WHERE id = :i"), {"i": row_id})
    return {k: json.loads(v) for k, v in res.mappings().one().items()}


def test_seed_lama_diganti_ubahan_pengguna_tetap(tmp_path: Path):
    url = _sqlite_url(tmp_path / "ter.db")
    cfg = _alembic_config(url)
    engine = create_engine(url)
    custom_c = [[None, 0.05]]
    try:
        command.upgrade(cfg, "e3a7c1d9b2f4")
        with engine.begin() as conn:
            # Kondisi DB produksi lama: seed berisi tabel keliru; ter_c sudah
            # diubah pengguna lewat halaman Tarif & Rate.
            conn.execute(
                text("UPDATE pph21_configs SET ter_a=:a, ter_b=:b, ter_c=:c WHERE id=:i"),
                {
                    "a": json.dumps(mig._OLD_TER_A),
                    "b": json.dumps(mig._OLD_TER_B),
                    "c": json.dumps(custom_c),
                    "i": _SEED_PPH21,
                },
            )
            conn.execute(
                text("UPDATE bpjs_configs SET jkk_rates=:j WHERE id=:i"),
                {"j": json.dumps(mig._OLD_JKK), "i": _SEED_BPJS},
            )

        command.upgrade(cfg, "f4b8d2a6c1e9")
        with engine.connect() as conn:
            pph = _row(conn, "pph21_configs", _SEED_PPH21, "ter_a, ter_b, ter_c")
            jkk = _row(conn, "bpjs_configs", _SEED_BPJS, "jkk_rates")["jkk_rates"]
        assert pph["ter_a"] == mig._NEW_TER_A
        assert pph["ter_a"][-1] == [None, 0.34]
        assert pph["ter_b"] == mig._NEW_TER_B
        assert pph["ter_c"] == custom_c
        assert jkk == mig._NEW_JKK

        command.downgrade(cfg, "e3a7c1d9b2f4")
        with engine.connect() as conn:
            pph = _row(conn, "pph21_configs", _SEED_PPH21, "ter_a, ter_c")
            jkk = _row(conn, "bpjs_configs", _SEED_BPJS, "jkk_rates")["jkk_rates"]
        assert pph["ter_a"] == mig._OLD_TER_A
        assert pph["ter_c"] == custom_c
        assert jkk == mig._OLD_JKK
    finally:
        engine.dispose()


def test_konstanta_kode_sama_dengan_nilai_migrasi():
    """Seed baru (konstanta app) harus sama dengan nilai koreksi migrasi."""
    from app.modules.bpjs.engine import JKK_RATES
    from app.modules.payroll.tax import TER_A, TER_B, TER_C

    def ser(t):
        return [[None if u == float("inf") else int(u), r] for u, r in t]

    assert ser(TER_A) == mig._NEW_TER_A
    assert ser(TER_B) == mig._NEW_TER_B
    assert ser(TER_C) == mig._NEW_TER_C
    assert {str(k): v for k, v in JKK_RATES.items()} == mig._NEW_JKK
