"""Billing menyala bawaan di produksi, tenant lama tanpa langganan aman."""

import uuid
from pathlib import Path

import pytest
from alembic import command
from app.core.config import Settings
from sqlalchemy import create_engine, inspect, text

from tests.test_migrations import _alembic_config, _sqlite_url

STRONG_KEY = "x" * 40


@pytest.fixture
def tanpa_env_billing(monkeypatch):
    for name in ("APP_MODE", "BILLING_RENEWAL_ENFORCEMENT", "APP_ENV"):
        monkeypatch.delenv(name, raising=False)


def test_produksi_bawaan_commercial_dan_renewal_ditegakkan(tanpa_env_billing):
    s = Settings(_env_file=None, app_env="production", secret_key=STRONG_KEY)
    assert s.app_mode == "commercial"
    assert s.billing_renewal_enforcement is True


def test_produksi_tetap_bisa_dioverride_env(tanpa_env_billing, monkeypatch):
    monkeypatch.setenv("APP_MODE", "internal")
    monkeypatch.setenv("BILLING_RENEWAL_ENFORCEMENT", "false")
    s = Settings(_env_file=None, app_env="production", secret_key=STRONG_KEY)
    assert s.app_mode == "internal"
    assert s.billing_renewal_enforcement is False


def test_dev_tetap_internal(tanpa_env_billing):
    s = Settings(_env_file=None, app_env="dev")
    assert s.app_mode == "internal"
    assert s.billing_renewal_enforcement is False


def _isi_baris(conn, table: str, values: dict) -> None:
    """Isi kolom NOT NULL tanpa default dengan nilai dummy sesuai tipe."""
    cols = inspect(conn).get_columns(table)
    row = dict(values)
    for col in cols:
        if col["name"] in row or col["nullable"] or col.get("default") is not None:
            continue
        typ = str(col["type"]).upper()
        if "INT" in typ or "NUMERIC" in typ or "BOOL" in typ:
            row[col["name"]] = 0
        elif "DATE" in typ or "TIME" in typ:
            row[col["name"]] = "2026-12-01 00:00:00"
        else:
            row[col["name"]] = f"x-{uuid.uuid4().hex[:8]}"
    names = ", ".join(row)
    params = ", ".join(f":{k}" for k in row)
    conn.execute(text(f"INSERT INTO {table} ({names}) VALUES ({params})"), row)


def test_migrasi_tenant_lama_tanpa_langganan_jadi_internal(tmp_path: Path):
    url = _sqlite_url(tmp_path / "billing.db")
    cfg = _alembic_config(url)
    engine = create_engine(url)
    ids = {k: uuid.uuid4().hex for k in ("gratis", "langganan", "komersial", "batal")}
    try:
        command.upgrade(cfg, "a9c3e5f7b1d2")
        with engine.begin() as conn:
            for key, tid in ids.items():
                mode = "commercial" if key == "komersial" else "inherit"
                _isi_baris(
                    conn,
                    "tenants",
                    {"id": tid, "name": key, "slug": key, "billing_mode": mode},
                )
            for key, status in (("langganan", "active"), ("batal", "cancelled")):
                _isi_baris(
                    conn,
                    "tenant_subscriptions",
                    {"id": uuid.uuid4().hex, "tenant_id": ids[key], "status": status},
                )

        command.upgrade(cfg, "b2d4f6a8c0e1")
        with engine.connect() as conn:
            modes = dict(conn.execute(text("SELECT slug, billing_mode FROM tenants")).all())
        assert modes["gratis"] == "internal"
        assert modes["batal"] == "internal"
        assert modes["langganan"] == "inherit"
        assert modes["komersial"] == "commercial"
    finally:
        engine.dispose()
