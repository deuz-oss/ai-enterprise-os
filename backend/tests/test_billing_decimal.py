"""Audit 2026-11-11 C10 (bagian Decimal): saldo wallet & ledger dihitung
dalam Decimal 2 desimal, bukan float. Dulu `float(balance) + amount`
membuat debit pecahan rupiah (biaya AI) menyimpang dari nilai sen."""

from decimal import Decimal
from uuid import UUID

from app.core.money import to_money

from tests.conftest import _auth_header
from tests.test_billing import _default_tenant_id, _seed_subscription_and_cycle, _set_commercial


def test_to_money_dua_desimal_setengah_ke_atas():
    assert to_money(0.1) + to_money(0.2) == Decimal("0.30")
    assert to_money("0.005") == Decimal("0.01")
    assert to_money(-0.005) == Decimal("-0.01")
    assert to_money(None) == Decimal("0.00")


def _session(client, cycle_included: float):
    from app.core.tenancy import set_tenant

    _auth_header(client)
    tenant_id = _default_tenant_id(client)
    _set_commercial(client, tenant_id)
    _seed_subscription_and_cycle(client, tenant_id, cycle_included=cycle_included)
    db = client.testing_session()
    tid = UUID(tenant_id)
    set_tenant(tid)
    return db, tid


def test_debit_pecahan_tidak_menyisakan_galat_float(client):
    from app.core.tenancy import set_tenant
    from app.modules.billing.service import (
        _get_or_create_credit_account,
        record_credit_transaction,
        total_remaining,
    )

    db, tid = _session(client, cycle_included=0)
    try:
        record_credit_transaction(db, amount=0.1, ref_event="test.topup")
        record_credit_transaction(db, amount=0.2, ref_event="test.topup")
        db.commit()
        # float: 0.1 + 0.2 - 0.3 = 5.55e-17, bukan 0. Debit 0,30 harus pas
        # menghabiskan saldo, tidak ditolak dan tidak menyisakan "debu".
        rows = record_credit_transaction(db, amount=-0.3, ref_event="test.debit")
        db.commit()

        account = _get_or_create_credit_account(db, tid)
        assert account.balance == Decimal("0.00")
        assert isinstance(account.balance, Decimal)
        assert rows[-1].balance_after == Decimal("0.00")
        assert total_remaining(db, tid) == Decimal("0.00")
    finally:
        set_tenant(None)
        db.close()


def test_debit_ai_berulang_tetap_eksak_dan_siklus_lalu_saldo(client):
    from app.core.tenancy import set_tenant
    from app.modules.billing.models import CreditTransactionType
    from app.modules.billing.service import (
        _get_or_create_credit_account,
        get_balance_summary,
        record_credit_transaction,
    )

    db, tid = _session(client, cycle_included=1)
    try:
        account = _get_or_create_credit_account(db, tid)
        account.balance = Decimal("10.00")
        db.commit()
        for _ in range(7):
            record_credit_transaction(db, amount=-0.15, ref_event="ai_usage", allow_negative=True)
        db.commit()
        # 7 x 0,15 = 1,05: 1,00 dari siklus, 0,05 dari saldo top-up.
        account = _get_or_create_credit_account(db, tid)
        assert account.balance == Decimal("9.95")
        summary = get_balance_summary(db, tid)
        assert summary["cycle_remaining"] == 0.0
        assert summary["credit_balance"] == 9.95

        # Debit yang melintasi siklus menghasilkan baris debit_cycle + debit_credit
        # yang jumlahnya sama persis dengan nominal debit.
        from app.modules.billing.models import CreditTransaction
        from sqlalchemy import select

        txs = db.scalars(
            select(CreditTransaction).where(CreditTransaction.ref_event == "ai_usage")
        ).all()
        assert sum(t.amount for t in txs) == Decimal("-1.05")
        assert {t.type for t in txs} == {
            CreditTransactionType.debit_cycle,
            CreditTransactionType.debit_credit,
        }
    finally:
        set_tenant(None)
        db.close()
