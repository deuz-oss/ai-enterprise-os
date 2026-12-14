"""`scripts/migrate.py` pada database berisi data tanpa tabel alembic_version.

Skrip dijalankan sebagai subproses seperti di container: di proses pytest semua
model sudah ter-import, sehingga import model yang tertinggal tidak akan ketahuan.
"""

import os
import subprocess
import sys

from alembic import command
from app.core.database import Base
from sqlalchemy import create_engine, inspect, text

from tests.test_migrations import BACKEND_DIR, _alembic_config, _sqlite_url

TABEL_TARIF = ("pph21_configs", "bpjs_configs", "billing_tax_configs", "bank_fee_configs")


def _jalankan_migrate(url: str) -> subprocess.CompletedProcess[str]:
    env = os.environ | {
        "APP_ENV": "test",
        "DATABASE_URL": url,
        "ALEMBIC_DATABASE_URL": url,
        "PYTHONPATH": str(BACKEND_DIR),
    }
    return subprocess.run(
        [sys.executable, "scripts/migrate.py"],
        cwd=BACKEND_DIR,
        env=env,
        capture_output=True,
        text=True,
    )


def _db_tanpa_versi(url: str, revision: str) -> None:
    command.upgrade(_alembic_config(url), revision)
    engine = create_engine(url)
    with engine.begin() as conn:
        conn.execute(text("DROP TABLE alembic_version"))
    engine.dispose()


def _revisi(url: str) -> str | None:
    engine = create_engine(url)
    try:
        if not inspect(engine).has_table("alembic_version"):
            return None
        with engine.connect() as conn:
            return conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
    finally:
        engine.dispose()


def _kolom_tarif(url: str) -> list[bool]:
    engine = create_engine(url)
    try:
        insp = inspect(engine)
        return ["tenant_id" in {c["name"] for c in insp.get_columns(t)} for t in TABEL_TARIF]
    finally:
        engine.dispose()


def test_tanpa_tenant_id_tarif_tetap_dimigrasi(tmp_path):
    url = _sqlite_url(tmp_path / "lama.db")
    _db_tanpa_versi(url, "d0f6b2c4e5a7")
    assert _kolom_tarif(url) == [False] * 4

    hasil = _jalankan_migrate(url)

    assert hasil.returncode == 0, hasil.stderr
    assert _kolom_tarif(url) == [True] * 4
    assert _revisi(url) is not None


def test_skema_lengkap_ditandai_head(tmp_path):
    url = _sqlite_url(tmp_path / "lengkap.db")
    engine = create_engine(url)
    Base.metadata.create_all(engine)
    engine.dispose()

    hasil = _jalankan_migrate(url)

    assert hasil.returncode == 0, hasil.stderr
    assert "stamp head" in hasil.stdout
    assert _revisi(url) is not None


def test_skema_tertinggal_lain_tidak_ditandai(tmp_path):
    url = _sqlite_url(tmp_path / "tertinggal.db")
    _db_tanpa_versi(url, "c9e5a1b3d4f6")

    hasil = _jalankan_migrate(url)

    assert hasil.returncode == 1, hasil.stdout
    assert "ai_interview" in hasil.stderr
    assert _revisi(url) is None
    assert _kolom_tarif(url) == [False] * 4
