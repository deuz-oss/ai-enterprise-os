"""Modul KPI & Sasaran: aturan skor (fungsi murni) dan alur lengkap
susun → ajukan → review koordinator → kunci direksi → check-in → papan →
review kuartal, termasuk batas hak per peran."""

from datetime import date
from decimal import Decimal

import pytest
from app.modules.auth.schemas import UserCreate
from app.modules.kpi import scoring
from app.modules.kpi import service as kpi_service
from app.modules.kpi.models import KpiAggregation, KpiDirection

from tests.conftest import _auth_header, _login_header, _seed_user_idempotent

API = "/api/v1/kpi"
TH = scoring.Thresholds()


# ------------------------------------------------------------------ scoring


def test_achievement_naik_dan_turun():
    up = KpiDirection.up
    down = KpiDirection.down
    assert scoring.achievement(Decimal("100"), Decimal("95"), up) == Decimal("0.95")
    # Arah turun: makin kecil aktual makin baik.
    assert scoring.achievement(Decimal("10"), Decimal("20"), down) == Decimal("0.5")
    assert scoring.achievement(Decimal("10"), Decimal("0"), down) == Decimal("1")
    # Rencana 0 arah naik: tercapai bila aktual >= 0.
    assert scoring.achievement(Decimal("0"), Decimal("3"), up) == Decimal("1")


def test_warna_kpi_dan_departemen_mengikuti_batas():
    assert scoring.kpi_band(Decimal("1.00"), TH) == "green"
    assert scoring.kpi_band(Decimal("0.92"), TH) == "yellow"
    assert scoring.kpi_band(Decimal("0.80"), TH) == "red"
    assert scoring.kpi_band(None, TH) is None
    assert scoring.dept_band(Decimal("96"), TH) == "green"
    assert scoring.dept_band(Decimal("90"), TH) == "yellow"
    assert scoring.dept_band(Decimal("70"), TH) == "red"
    custom = scoring.Thresholds(kpi_green_min=Decimal("95"))
    assert scoring.kpi_band(Decimal("0.96"), custom) == "green"


def test_skor_departemen_dengan_plafon_dan_cakupan():
    res = scoring.dept_score(
        [
            (Decimal("40"), Decimal("1.2")),  # dipotong plafon 100%
            (Decimal("30"), Decimal("0.5")),
            (Decimal("30"), None),  # belum check-in: tidak menurunkan skor
        ],
        TH,
    )
    # (40*1 + 30*0.5) / 70 * 100 = 78.57
    assert res.score == Decimal("78.6")
    assert res.coverage == Decimal("70.0")
    assert scoring.dept_score([(Decimal("50"), None)], TH).score is None


def test_rencana_bulanan_dan_agregasi():
    target = Decimal("120")
    assert scoring.plan_for_month(target, KpiAggregation.sum, [None] * 12, 3) == Decimal("10")
    assert scoring.plan_for_month(target, KpiAggregation.average, [None] * 12, 3) == target
    explicit = [None] * 12
    explicit[2] = Decimal("7")
    assert scoring.plan_for_month(target, KpiAggregation.sum, explicit, 3) == Decimal("7")

    rows = [(1, Decimal("10"), Decimal("8")), (2, Decimal("10"), Decimal("12"))]
    total = scoring.aggregate(rows, KpiAggregation.sum, KpiDirection.up)
    assert total is not None and total.ratio == Decimal("1")
    last = scoring.aggregate(rows, KpiAggregation.last, KpiDirection.up)
    assert last is not None and last.actual == Decimal("12")
    assert scoring.aggregate([], KpiAggregation.sum, KpiDirection.up) is None


# ------------------------------------------------------------------ alur


def _seed(client, email: str, name: str, role: str) -> dict[str, str]:
    from app.core.bootstrap import ensure_default_tenant

    db = client.testing_session()
    try:
        tenant = ensure_default_tenant(db)
        _seed_user_idempotent(
            db,
            UserCreate(email=email, full_name=name, password="rahasia-123", role=role),
            tenant_id=tenant.id,
        )
    finally:
        db.close()
    return _login_header(client, email, "rahasia-123")


def _me(client, headers) -> dict:
    resp = client.get(f"{API}/me", headers=headers)
    assert resp.status_code == 200, resp.text
    return resp.json()


@pytest.fixture()
def maret_2027(monkeypatch):
    monkeypatch.setattr(kpi_service, "today", lambda: date(2027, 3, 10))


@pytest.fixture()
def setup(client, maret_2027):
    admin = _auth_header(client)
    director = _seed(client, "dir@example.com", "Direktur", "management")
    head = _seed(client, "ops@example.com", "Head Ops", "operations")
    other_head = _seed(client, "fin@example.com", "Head Fin", "finance")
    admin_id = _me(client, admin)["user_id"]
    director_id = _me(client, director)["user_id"]
    head_id = _me(client, head)["user_id"]
    other_id = _me(client, other_head)["user_id"]

    resp = client.post(f"{API}/departments/defaults", headers=admin)
    assert resp.status_code == 200, resp.text
    depts = {d["name"]: d for d in resp.json()}
    assert list(depts) == [
        "Operations",
        "Business Development",
        "Recruitment",
        "Finance",
        "HR & GA",
    ]
    for name, uid in (("Operations", head_id), ("Finance", other_id)):
        d = depts[name]
        resp = client.put(
            f"{API}/departments/{d['id']}",
            headers=admin,
            json={"name": name, "head_user_id": uid, "sort_order": d["sort_order"]},
        )
        assert resp.status_code == 200, resp.text

    resp = client.put(
        f"{API}/settings",
        headers=admin,
        json={"coordinator_user_id": admin_id, "director_user_ids": [director_id]},
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["director_names"] == ["Direktur"]

    resp = client.post(
        f"{API}/periods",
        headers=admin,
        json={"year": 2027, "company_goal": "Tumbuh sehat 2027"},
    )
    assert resp.status_code == 201, resp.text
    return {
        "admin": admin,
        "director": director,
        "head": head,
        "other_head": other_head,
        "head_id": head_id,
        "period_id": resp.json()["id"],
        "ops_id": depts["Operations"]["id"],
    }


def _items_payload(head_id):
    return [
        {"name": "Fill rate", "unit": "%", "weight": 30, "target": 95, "pic_user_id": head_id},
        {"name": "Turnover", "unit": "%", "weight": 25, "target": 5, "direction": "down",
         "pic_label": "Tim Ops"},
        {"name": "Klien aktif", "unit": "klien", "weight": 25, "target": 120,
         "aggregation": "sum", "pic_label": "Tim Ops"},
        {"name": "Absensi tepat waktu", "unit": "%", "weight": 20, "target": 98,
         "pic_label": "Tim Ops"},
    ]  # fmt: skip


def _build_objective(client, s) -> dict:
    resp = client.post(
        f"{API}/periods/{s['period_id']}/objectives",
        headers=s["head"],
        json={"department_id": s["ops_id"], "title": "Layanan outsourcing yang andal"},
    )
    assert resp.status_code == 201, resp.text
    obj = resp.json()
    assert obj["can_edit"] is True
    for payload in _items_payload(s["head_id"]):
        resp = client.post(f"{API}/objectives/{obj['id']}/items", headers=s["head"], json=payload)
        assert resp.status_code == 201, resp.text
        obj = resp.json()
    return obj


def test_alur_susun_review_kunci_checkin_dan_review(client, setup):
    s = setup
    obj = _build_objective(client, s)
    assert obj["total_weight"] == "100.00" or Decimal(obj["total_weight"]) == 100
    assert all(c["ok"] for c in obj["checks"]), obj["checks"]
    oid = obj["id"]

    # Head lain tidak boleh menyusun KPI departemen ini.
    resp = client.patch(
        f"{API}/objectives/{oid}", headers=s["other_head"], json={"title": "Diubah orang lain"}
    )
    assert resp.status_code == 403

    # Check-in sebelum dikunci ditolak.
    item_id = obj["items"][0]["id"]
    resp = client.put(
        f"{API}/items/{item_id}/checkins/1", headers=s["head"], json={"actual_value": 96}
    )
    assert resp.status_code == 400

    resp = client.post(f"{API}/objectives/{oid}/submit", headers=s["head"])
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "submitted"
    assert resp.json()["can_edit"] is False

    # Koordinator mengembalikan dengan satu KPI ditandai revisi.
    turnover = obj["items"][1]["id"]
    resp = client.post(
        f"{API}/objectives/{oid}/review",
        headers=s["admin"],
        json={
            "decision": "return",
            "items": [{"item_id": turnover, "status": "revise", "note": "Target terlalu longgar"}],
        },
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "returned"

    resp = client.patch(f"{API}/items/{turnover}", headers=s["head"], json={"target": 4})
    assert resp.status_code == 200, resp.text
    revised = next(i for i in resp.json()["items"] if i["id"] == turnover)
    assert revised["review_status"] == "pending"

    assert client.post(f"{API}/objectives/{oid}/submit", headers=s["head"]).status_code == 200

    # Direksi belum bisa mengunci sebelum koordinator mereview.
    assert client.post(f"{API}/objectives/{oid}/lock", headers=s["director"]).status_code == 400
    # Head tidak bisa mereview pengajuannya sendiri.
    resp = client.post(
        f"{API}/objectives/{oid}/review", headers=s["head"], json={"decision": "approve"}
    )
    assert resp.status_code == 403

    resp = client.post(
        f"{API}/objectives/{oid}/review", headers=s["admin"], json={"decision": "approve"}
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["status"] == "reviewed"

    resp = client.post(f"{API}/objectives/{oid}/lock", headers=s["director"])
    assert resp.status_code == 200, resp.text
    locked = resp.json()
    assert locked["status"] == "locked"
    assert locked["locked_by_name"] == "Direktur"

    # Setelah dikunci, KPI tidak bisa diubah lagi.
    resp = client.patch(f"{API}/items/{item_id}", headers=s["head"], json={"target": 90})
    assert resp.status_code == 400

    # Check-in Januari & Februari. Bulan April belum berjalan (hari ini 10 Mar 2027).
    url = f"{API}/items/{item_id}/checkins"
    assert client.put(f"{url}/4", headers=s["head"], json={"actual_value": 90}).status_code == 400
    # Head departemen lain tidak boleh check-in.
    resp = client.put(f"{url}/1", headers=s["other_head"], json={"actual_value": 96})
    assert resp.status_code == 403
    resp = client.put(f"{url}/1", headers=s["head"], json={"actual_value": 96})
    assert resp.status_code == 200, resp.text
    # Merah (80/95 = 84%) wajib catatan.
    resp = client.put(f"{url}/2", headers=s["head"], json={"actual_value": 80})
    assert resp.status_code == 400
    resp = client.put(
        f"{url}/2",
        headers=s["head"],
        json={
            "actual_value": 80,
            "note": "Dua klien baru menarik tenaga mendadak",
            "evidence_url": "https://drive.google.com/x",
        },
    )
    assert resp.status_code == 200, resp.text
    jan = next(c for c in resp.json()["items"][0]["checkins"] if c["month"] == 1)
    feb = next(c for c in resp.json()["items"][0]["checkins"] if c["month"] == 2)
    assert jan["band"] == "green"
    # Batas check-in Januari = 5 Feb 2027; hari ini 10 Mar → terlambat.
    assert jan["is_late"] is True
    assert feb["band"] == "red" and feb["is_late"] is True

    # Bukti harus tautan http(s).
    resp = client.put(
        f"{url}/1", headers=s["head"], json={"actual_value": 96, "evidence_url": "javascript:x"}
    )
    assert resp.status_code == 422

    turnover_url = f"{API}/items/{turnover}/checkins/1"
    resp = client.put(turnover_url, headers=s["head"], json={"actual_value": 3})
    assert resp.status_code == 200, resp.text

    board = client.get(f"{API}/periods/{s['period_id']}/board", headers=s["director"])
    assert board.status_code == 200, board.text
    body = board.json()
    ops = next(d for d in body["departments"] if d["department_name"] == "Operations")
    assert ops["status"] == "locked"
    assert ops["kpi_count"] == 4
    assert ops["ytd_score"] is not None
    assert ops["missing_checkins"] > 0  # dua KPI belum check-in Jan & Feb
    assert body["company_score"] == ops["ytd_score"]
    assert any(r["name"] == "Fill rate" for r in body["red_items"])
    assert body["last_month"] == 2
    assert body["checkin_deadline"] == "2027-03-05"

    # Review Q1: head mengisi catatan & tindak lanjut, direksi menyetujui skor.
    rurl = f"{API}/periods/{s['period_id']}/reviews/{s['ops_id']}/1"
    resp = client.put(
        rurl,
        headers=s["head"],
        json={"went_well": "Fill rate Januari hijau", "obstacles": "Penarikan tenaga"},
    )
    assert resp.status_code == 204, resp.text
    resp = client.post(
        f"{rurl}/actions",
        headers=s["head"],
        json={"title": "Siapkan tenaga cadangan", "pic_label": "Head Ops"},
    )
    assert resp.status_code == 204, resp.text
    # Head tidak bisa menyetujui skor sendiri.
    assert client.post(f"{rurl}/approve", headers=s["head"]).status_code == 403
    resp = client.post(f"{rurl}/approve", headers=s["director"])
    assert resp.status_code == 204, resp.text

    reviews = client.get(
        f"{API}/periods/{s['period_id']}/reviews?quarter=1", headers=s["head"]
    ).json()
    ops_review = next(r for r in reviews if r["department_name"] == "Operations")
    assert ops_review["status"] == "approved"
    assert ops_review["score"] == ops_review["live_score"]
    assert ops_review["can_edit"] is False
    assert ops_review["went_well"] == "Fill rate Januari hijau"
    action = ops_review["actions"][0]
    # Tindak lanjut tetap bisa dicentang selesai, tapi isinya terkunci.
    resp = client.patch(
        f"{API}/review-actions/{action['id']}", headers=s["head"], json={"is_done": True}
    )
    assert resp.status_code == 204
    resp = client.patch(
        f"{API}/review-actions/{action['id']}", headers=s["head"], json={"title": "Ganti"}
    )
    assert resp.status_code == 400

    # Direksi membuka kunci → kembali ke head dengan catatan.
    resp = client.post(f"{API}/objectives/{oid}/reopen", headers=s["director"], json={})
    assert resp.status_code == 400
    resp = client.post(
        f"{API}/objectives/{oid}/reopen",
        headers=s["director"],
        json={"note": "Tambah KPI kepuasan klien"},
    )
    assert resp.status_code == 200, resp.text
    reopened = resp.json()
    assert reopened["status"] == "returned"
    actions = [a["action"] for a in reopened["activities"]]
    assert "unlocked" in actions and "locked" in actions and "checkin" in actions


def test_pengajuan_ditolak_bila_bobot_tidak_100(client, setup):
    s = setup
    obj = _build_objective(client, s)
    first = obj["items"][0]["id"]
    resp = client.patch(f"{API}/items/{first}", headers=s["head"], json={"weight": 10})
    assert resp.status_code == 200
    weight_check = next(c for c in resp.json()["checks"] if c["key"] == "weight")
    assert weight_check["ok"] is False
    resp = client.post(f"{API}/objectives/{obj['id']}/submit", headers=s["head"])
    assert resp.status_code == 400
    assert "bobot" in resp.json()["detail"].lower()


def test_hak_pengaturan_dan_karyawan(client, setup):
    s = setup
    # Head biasa tidak boleh mengubah pengaturan atau departemen.
    assert client.put(f"{API}/settings", headers=s["head"], json={}).status_code == 403
    resp = client.post(f"{API}/departments", headers=s["head"], json={"name": "Legal"})
    assert resp.status_code == 403
    # Batas kuning di atas hijau ditolak.
    resp = client.put(
        f"{API}/settings", headers=s["admin"], json={"kpi_green_min": 90, "kpi_yellow_min": 95}
    )
    assert resp.status_code == 400
    # Departemen contoh hanya bila daftar kosong.
    assert client.post(f"{API}/departments/defaults", headers=s["admin"]).status_code == 400
    # Periode tahun yang sama tidak boleh dobel.
    assert client.post(f"{API}/periods", headers=s["admin"], json={"year": 2027}).status_code == 400

    karyawan = _seed(client, "pekerja@example.com", "Pekerja", "karyawan")
    assert client.get(f"{API}/me", headers=karyawan).status_code == 403

    me = _me(client, s["head"])
    assert me["is_admin"] is False and me["is_director"] is False
    assert me["head_department_ids"] == [s["ops_id"]]


def test_visibilitas_own_membatasi_papan(client, setup):
    s = setup
    _build_objective(client, s)
    resp = client.put(
        f"{API}/settings",
        headers=s["admin"],
        json={
            "coordinator_user_id": _me(client, s["admin"])["user_id"],
            "director_user_ids": [_me(client, s["director"])["user_id"]],
            "visibility": "own",
        },
    )
    assert resp.status_code == 200, resp.text
    board = client.get(f"{API}/periods/{s['period_id']}/board", headers=s["other_head"]).json()
    names = [d["department_name"] for d in board["departments"]]
    assert names == ["Finance"]
    # Direksi tetap melihat semua.
    board = client.get(f"{API}/periods/{s['period_id']}/board", headers=s["director"]).json()
    assert len(board["departments"]) == 5


def test_get_settings_aman_saat_request_paralel_membuat_baris_bersamaan():
    """Request paralel yang kalah balapan (UNIQUE) membaca baris pemenang, bukan 500."""
    from unittest.mock import MagicMock

    from sqlalchemy.exc import IntegrityError

    pemenang = object()
    db = MagicMock()
    db.execute.return_value.scalars.return_value.first.side_effect = [None, pemenang]
    db.commit.side_effect = IntegrityError("INSERT", {}, Exception("UNIQUE"))

    assert kpi_service.get_settings(db) is pemenang
    db.rollback.assert_called_once()
