"""Absensi mobile anti-curang: lokasi palsu, perpindahan mustahil,
pengenalan wajah (self-hosted, dengan persetujuan) dan push FCM."""

from datetime import UTC, date, datetime, timedelta
from unittest.mock import patch
from uuid import UUID

import pytest
from app.core.config import get_settings
from app.core.face import FaceServiceError

from tests.test_mobile_absensi import _clock, _setup_linked_karyawan


@pytest.fixture(autouse=True)
def _no_network():
    with (
        patch("app.core.geocoding.reverse_geocode", return_value=None),
        patch("app.modules.ess.service.storage.put_object", return_value="key"),
        patch("app.modules.ess.service.storage.delete_object", return_value=None),
    ):
        yield


class FakeFace:
    """Penyedia wajah palsu: skor verifikasi diatur per test."""

    def __init__(self, score: float = 0.99, fail: bool = False):
        self.score = score
        self.fail = fail
        self.enrolled: set[str] = set()

    def enroll(self, subject, image, mime):
        if self.fail:
            raise FaceServiceError("Server pengenalan wajah tidak dapat dihubungi")
        self.enrolled.add(subject)

    def verify(self, subject, image, mime):
        if self.fail:
            raise FaceServiceError("Server pengenalan wajah tidak dapat dihubungi")
        return self.score

    def delete(self, subject):
        self.enrolled.discard(subject)


@pytest.fixture
def face(monkeypatch):
    fake = FakeFace()
    settings = get_settings()
    monkeypatch.setattr(settings, "face_recognition_provider", "compreface")
    monkeypatch.setattr(settings, "face_recognition_url", "http://compreface.local")
    monkeypatch.setattr(settings, "face_recognition_mode", "flag")
    monkeypatch.setattr("app.core.face.get_face_provider", lambda: fake)
    return fake


def _clock_mock(client, headers, direction, **extra):
    return client.post(
        f"/api/v1/me/attendance/clock-{direction}",
        headers=headers,
        files={"file": ("selfie.jpg", b"fake-jpeg-bytes", "image/jpeg")},
        data={"latitude": "-6.2", "longitude": "106.816666", **extra},
    )


def _enroll(client, headers, consent="true"):
    return client.post(
        "/api/v1/me/face",
        headers=headers,
        files={"file": ("wajah.jpg", b"fake-jpeg-bytes", "image/jpeg")},
        data={"consent": consent},
    )


def _today_record(client, emp_id):
    from app.modules.attendance.models import AttendanceRecord

    db = client.testing_session()
    try:
        return (
            db.query(AttendanceRecord)
            .filter(AttendanceRecord.employee_id == UUID(emp_id))
            .order_by(AttendanceRecord.date.desc())
            .first()
        )
    finally:
        db.close()


# ---------- Lokasi palsu & perpindahan mustahil ----------


def test_lokasi_palsu_ditolak_dan_tercatat_di_audit(client):
    _, emp, emp_id = _setup_linked_karyawan(client)
    resp = _clock_mock(client, emp, "in", is_mocked="true")
    assert resp.status_code == 422
    assert "Lokasi palsu" in resp.json()["detail"]
    assert _today_record(client, emp_id) is None

    from app.modules.audit.models import AuditLog

    db = client.testing_session()
    try:
        assert (
            db.query(AuditLog).filter(AuditLog.action == "attendance.mock_location_blocked").count()
            == 1
        )
    finally:
        db.close()

    # GPS asli tetap bisa clock-in seperti biasa.
    ok = _clock_mock(client, emp, "in", is_mocked="false", accuracy="12.5")
    assert ok.status_code == 200, ok.text
    assert ok.json()["anomaly"] is None


def test_lokasi_palsu_boleh_bila_penolakan_dimatikan(client, monkeypatch):
    monkeypatch.setattr(get_settings(), "attendance_reject_mock_location", False)
    _, emp, _ = _setup_linked_karyawan(client)
    assert _clock_mock(client, emp, "in", is_mocked="true").status_code == 200


def test_perpindahan_mustahil_ditandai_tidak_ditolak(client):
    from app.modules.attendance.models import AttendanceRecord, AttendanceStatus

    _, emp, emp_id = _setup_linked_karyawan(client)
    # Kemarin pulang di Surabaya 30 menit lalu (dibuat langsung di DB).
    db = client.testing_session()
    try:
        from app.modules.hrd.models import Employee

        employee = db.get(Employee, UUID(emp_id))
        db.add(
            AttendanceRecord(
                tenant_id=employee.tenant_id,
                employee_id=employee.id,
                date=date.today() - timedelta(days=1),
                status=AttendanceStatus.hadir,
                clock_in=datetime.now(UTC) - timedelta(hours=9),
                clock_in_geo="-7.2575,112.7521",
                clock_out=datetime.now(UTC) - timedelta(minutes=30),
                clock_out_geo="-7.2575,112.7521",
            )
        )
        db.commit()
    finally:
        db.close()

    resp = _clock(client, emp, "in")  # Jakarta, ~660 km dalam 30 menit
    assert resp.status_code == 200, resp.text
    assert "Pindah" in resp.json()["anomaly"]
    record = _today_record(client, emp_id)
    assert record.date == date.today()
    assert record.anomaly_note.startswith("Masuk: Pindah")


def test_akurasi_gps_rendah_ditandai(client):
    _, emp, _ = _setup_linked_karyawan(client)
    resp = _clock_mock(client, emp, "in", accuracy="1500")
    assert resp.status_code == 200
    assert "Akurasi GPS rendah" in resp.json()["anomaly"]


# ---------- Pengenalan wajah ----------


def test_status_wajah_nonaktif_dan_daftar_ditolak(client):
    _, emp, _ = _setup_linked_karyawan(client)
    status = client.get("/api/v1/me/face", headers=emp)
    assert status.status_code == 200
    body = status.json()
    assert body["enabled"] is False and body["enrolled"] is False
    assert "biometrik" in body["consent_text"]
    assert _enroll(client, emp).status_code == 409


def test_daftar_wajah_wajib_persetujuan(client, face):
    _, emp, _ = _setup_linked_karyawan(client)
    no_consent = _enroll(client, emp, consent="false")
    assert no_consent.status_code == 422
    ok = _enroll(client, emp)
    assert ok.status_code == 200, ok.text
    body = ok.json()
    assert body["enrolled"] is True
    assert body["consent_version"] == body["current_consent_version"]
    assert body["consent_at"]
    assert len(face.enrolled) == 1


def test_wajah_cocok_dan_tidak_cocok_mode_flag(client, face):
    _, emp, emp_id = _setup_linked_karyawan(client)
    # Belum daftar: clock-in tidak diverifikasi.
    face.score = 0.1
    first = _clock(client, emp, "in")
    assert first.status_code == 200
    assert first.json()["face_match_score"] is None

    assert _enroll(client, emp).status_code == 200
    face.score = 0.4
    out = _clock(client, emp, "out")
    assert out.status_code == 200
    assert "Wajah kurang cocok" in out.json()["anomaly"]
    record = _today_record(client, emp_id)
    assert record.face_match_score == pytest.approx(0.4)
    assert "Pulang: Wajah kurang cocok" in record.anomaly_note


def test_wajah_tidak_cocok_mode_block_ditolak(client, face, monkeypatch):
    monkeypatch.setattr(get_settings(), "face_recognition_mode", "block")
    _, emp, emp_id = _setup_linked_karyawan(client)
    assert _enroll(client, emp).status_code == 200
    face.score = 0.3
    resp = _clock(client, emp, "in")
    assert resp.status_code == 422
    assert "Wajah tidak cocok" in resp.json()["detail"]
    assert _today_record(client, emp_id) is None

    face.score = 0.97
    ok = _clock(client, emp, "in")
    assert ok.status_code == 200
    assert ok.json()["face_match_score"] == pytest.approx(0.97)
    assert ok.json()["anomaly"] is None


def test_server_wajah_mati_tidak_memblokir_absensi(client, face, monkeypatch):
    monkeypatch.setattr(get_settings(), "face_recognition_mode", "block")
    _, emp, _ = _setup_linked_karyawan(client)
    assert _enroll(client, emp).status_code == 200
    face.fail = True
    resp = _clock(client, emp, "in")
    assert resp.status_code == 200
    assert "Verifikasi wajah gagal" in resp.json()["anomaly"]


def test_tarik_persetujuan_hapus_data_wajah(client, face):
    _, emp, _ = _setup_linked_karyawan(client)
    assert _enroll(client, emp).status_code == 200
    assert face.enrolled
    resp = client.delete("/api/v1/me/face", headers=emp)
    assert resp.status_code == 200
    assert resp.json()["enrolled"] is False
    assert not face.enrolled
    # Setelah ditarik, clock-in tidak diverifikasi lagi walau skor rendah.
    face.score = 0.1
    assert _clock(client, emp, "in").json()["face_match_score"] is None


def test_compreface_ambil_skor_subject_karyawan():
    from app.core.face import CompreFaceProvider

    class Resp:
        status_code = 200

        def json(self):
            return {
                "result": [
                    {
                        "subjects": [
                            {"subject": "orang-lain", "similarity": 0.99},
                            {"subject": "emp-1", "similarity": 0.91},
                        ]
                    }
                ]
            }

    provider = CompreFaceProvider("http://cf.local/", "key")
    with patch("app.core.face.httpx.post", return_value=Resp()) as post:
        assert provider.verify("emp-1", b"x", "image/jpeg") == pytest.approx(0.91)
        assert provider.verify("emp-2", b"x", "image/jpeg") == 0.0
    url = post.call_args.args[0]
    assert url == "http://cf.local/api/v1/recognition/recognize"
    assert post.call_args.kwargs["headers"] == {"x-api-key": "key"}


# ---------- Push notifikasi ----------


def test_daftar_dan_lepas_token_perangkat(client):
    _, emp, _ = _setup_linked_karyawan(client)
    token = "fcm-token-" + "x" * 30
    status = client.get("/api/v1/me/notifications/push", headers=emp)
    assert status.json() == {"enabled": False, "devices": 0}
    reg = client.post("/api/v1/me/notifications/devices", headers=emp, json={"token": token})
    assert reg.status_code == 200, reg.text
    assert reg.json()["devices"] == 1
    # Daftar ulang token sama tidak menggandakan.
    again = client.post("/api/v1/me/notifications/devices", headers=emp, json={"token": token})
    assert again.json()["devices"] == 1
    rm = client.post("/api/v1/me/notifications/devices/remove", headers=emp, json={"token": token})
    assert rm.status_code == 204
    assert client.get("/api/v1/me/notifications/push", headers=emp).json()["devices"] == 0


def test_notify_mengantre_push_ke_perangkat_penerima(client, monkeypatch):
    from app.modules.notifications import service as notif_service

    _, emp, _ = _setup_linked_karyawan(client)
    token = "fcm-token-" + "y" * 30
    client.post("/api/v1/me/notifications/devices", headers=emp, json={"token": token})

    settings = get_settings()
    monkeypatch.setattr(settings, "fcm_project_id", "aeos-test")
    monkeypatch.setattr(settings, "fcm_service_account_file", "/tmp/sa.json")

    calls = []

    class InlineThread:
        def __init__(self, target, args, daemon):
            calls.append(args)

        def start(self):
            pass

    monkeypatch.setattr(notif_service.threading, "Thread", InlineThread)

    from app.modules.auth.service import get_by_email

    from tests.test_ess import KARYAWAN_EMAIL

    db = client.testing_session()
    try:
        user = get_by_email(db, KARYAWAN_EMAIL)
        from app.core.tenancy import tenant_context

        with tenant_context(user.tenant_id):
            notif_service.notify(db, user_id=user.id, title="Cuti disetujui", body="Selamat")
    finally:
        db.close()
    push_calls = [a for a in calls if len(a) == 5]
    assert len(push_calls) == 1
    _tenant, tokens, title, body, data = push_calls[0]
    assert tokens == [token]
    assert title == "Cuti disetujui"
    assert data["category"] == "leave"


def test_deliver_push_kembalikan_token_tidak_berlaku(monkeypatch):
    from app.core import push
    from app.modules.notifications.service import deliver_push

    sent = []

    def fake_send(token, title, body, data):
        if token == "mati":
            raise push.PushTokenInvalid(token)
        sent.append(token)

    monkeypatch.setattr(push, "send_to_token", fake_send)
    assert deliver_push(["hidup", "mati"], "Judul", None, {}) == ["mati"]
    assert sent == ["hidup"]


def test_send_to_token_format_pesan_fcm_v1(monkeypatch):
    from app.core import push

    settings = get_settings()
    monkeypatch.setattr(settings, "fcm_project_id", "aeos-test")
    monkeypatch.setattr(push, "_access_token", lambda: "akses")

    class Resp:
        status_code = 200
        text = "{}"

        def raise_for_status(self):
            pass

    with patch("app.core.push.httpx.post", return_value=Resp()) as post:
        push.send_to_token("tok", "Judul", "Isi", {"category": "attendance"})
    assert post.call_args.args[0] == (
        "https://fcm.googleapis.com/v1/projects/aeos-test/messages:send"
    )
    assert post.call_args.kwargs["headers"]["Authorization"] == "Bearer akses"
    msg = post.call_args.kwargs["json"]["message"]
    assert msg["token"] == "tok"
    assert msg["notification"] == {"title": "Judul", "body": "Isi"}
    assert msg["data"] == {"category": "attendance"}

    class Gone(Resp):
        status_code = 404
        text = '{"error": {"details": [{"errorCode": "UNREGISTERED"}]}}'

    with (
        patch("app.core.push.httpx.post", return_value=Gone()),
        pytest.raises(push.PushTokenInvalid),
    ):
        push.send_to_token("tok", "Judul", None)
