"""Regresi audit billing Desember 2026: balapan webhook vs timeout, cycle
ditutup dua kali, dan nomor percobaan renewal saat penegakan mati."""

from datetime import date, timedelta
from uuid import UUID

from sqlalchemy import select

from tests.billing_support import (  # noqa: F401 - fixture
    add_card,
    billing_env,
    run_in_tenant,
    set_period_end,
)
from tests.test_billing_auto_reload import _charges, _debit, _prepare, _reload_rows, _run_cron
from tests.test_billing_renewal import _paid_tenant


def test_webhook_sukses_saat_timeout_tidak_kredit_dobel(client, billing_env, monkeypatch):  # noqa: F811
    """Webhook sukses tiba selagi HTTP charge berjalan lalu HTTP timeout:
    status `succeeded` tidak boleh ditimpa `unknown` (rekonsiliasi
    berikutnya dulu menerapkan sukses kedua -> saldo auto-reload dobel)."""
    from app.core.payment.base import PaymentGatewayTimeout
    from app.core.payment.sandbox import SandboxPaymentAdapter
    from app.modules.billing import charges as charges_mod
    from app.modules.billing.models import PaymentCharge
    from app.modules.billing.service import now_utc

    _, tenant_id = _prepare(client)
    _debit(client, tenant_id, 20_000)
    charge = _charges(client, tenant_id)[0]

    def _webhook_lalu_timeout(self, **kwargs):
        def _succeed(db):
            c = db.get(PaymentCharge, charge.id)
            return charges_mod.apply_charge_success(db, c, provider_charge_id="pr-wh")

        assert run_in_tenant(client, tenant_id, _succeed) is True
        raise PaymentGatewayTimeout("timeout")

    monkeypatch.setattr(SandboxPaymentAdapter, "charge_saved_method", _webhook_lalu_timeout)
    _run_cron(client)
    assert _charges(client, tenant_id)[0].status.value == "succeeded"

    def _due(db):
        db.get(PaymentCharge, charge.id).next_retry_at = now_utc() - timedelta(minutes=1)
        db.commit()

    run_in_tenant(client, tenant_id, _due)
    _run_cron(client)
    assert _charges(client, tenant_id)[0].status.value == "succeeded"
    assert len(_reload_rows(client, tenant_id)) == 1


def test_cycle_tidak_ditutup_dua_kali(client, billing_env, monkeypatch):  # noqa: F811
    """Dua penutupan paralel (safety-net per request) membaca cycle lama
    yang sama: hanya satu yang boleh membuka cycle baru & mendebit."""
    from app.modules.billing import cycle_close
    from app.modules.billing.models import TenantBudgetCycle
    from app.modules.billing.service import _get_open_cycle

    _, tenant_id = _paid_tenant(client)
    tid = UUID(tenant_id)

    def _expire(db):
        cycle = _get_open_cycle(db, tid)
        cycle.period_start = date.today() - timedelta(days=31)
        cycle.period_end = date.today() - timedelta(days=1)
        db.commit()

    run_in_tenant(client, tenant_id, _expire)

    from app.core.tenancy import set_tenant

    stale_db = client.testing_session()
    try:
        set_tenant(tid)
        stale = _get_open_cycle(stale_db, tid)
        stale_db.commit()
        # Penutup pertama menang.
        assert run_in_tenant(
            client, tenant_id, lambda db: cycle_close.close_cycle_for_tenant(db, tid)
        )
        # Penutup kedua masih memegang cycle lama yang sudah ditutup.
        set_tenant(tid)
        monkeypatch.setattr(cycle_close, "_get_open_cycle", lambda db, t: stale)
        assert cycle_close.close_cycle_for_tenant(stale_db, tid) is None
    finally:
        set_tenant(None)
        stale_db.close()

    cycles = run_in_tenant(
        client, tenant_id, lambda db: list(db.execute(select(TenantBudgetCycle)).scalars())
    )
    assert len(cycles) == 2
    assert sum(1 for c in cycles if c.closed_at is None) == 1


def test_retry_renewal_gagal_dua_kali_tanpa_penegakan(client, billing_env):  # noqa: F811
    """Penegakan renewal mati: charge gagal tidak memajukan nomor percobaan,
    jadi retry kedua memakai idempotency key yang sama -> 500."""
    admin, tenant_id = _paid_tenant(client)
    card = add_card(client, admin, "sbx-tok-decline")
    set_period_end(client, tenant_id, -1)
    for _ in range(2):
        resp = client.post(
            "/api/v1/billing/subscription/retry-renewal",
            headers=admin,
            json={"payment_method_id": card["id"]},
        )
        assert resp.status_code == 200, resp.text
        assert resp.json()["status"] == "failed"
