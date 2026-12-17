"""Kirim notifikasi push lewat Firebase Cloud Messaging (API HTTP v1).

Aktif hanya bila FCM_PROJECT_ID dan FCM_SERVICE_ACCOUNT_FILE diisi.
Token akses OAuth dibuat dari service account (JWT RS256, butuh paket
`cryptography`) dan disimpan di memori sampai hampir kedaluwarsa.
Pengiriman best-effort: kegagalan dicatat di log, tidak mematahkan bisnis.
"""

import json
import logging
import threading
import time

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_TOKEN_URL = "https://oauth2.googleapis.com/token"
_SCOPE = "https://www.googleapis.com/auth/firebase.messaging"
_TIMEOUT = httpx.Timeout(10.0, connect=3.0)

_token_lock = threading.Lock()
_cached_token: tuple[str, float] | None = None


class PushTokenInvalid(Exception):
    """Token perangkat sudah tidak berlaku (aplikasi dihapus / token diganti)."""


def _access_token() -> str:
    """Token OAuth untuk FCM dari service account, di-cache sampai ~5 menit sebelum habis."""
    global _cached_token
    with _token_lock:
        now = time.time()
        if _cached_token and _cached_token[1] - 300 > now:
            return _cached_token[0]
        import jwt  # RS256 butuh paket cryptography

        settings = get_settings()
        with open(settings.fcm_service_account_file or "", encoding="utf-8") as fh:
            sa = json.load(fh)
        assertion = jwt.encode(
            {
                "iss": sa["client_email"],
                "scope": _SCOPE,
                "aud": _TOKEN_URL,
                "iat": int(now),
                "exp": int(now) + 3600,
            },
            sa["private_key"],
            algorithm="RS256",
        )
        resp = httpx.post(
            _TOKEN_URL,
            data={
                "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                "assertion": assertion,
            },
            timeout=_TIMEOUT,
        )
        resp.raise_for_status()
        data = resp.json()
        _cached_token = (data["access_token"], now + float(data.get("expires_in", 3600)))
        return _cached_token[0]


def send_to_token(
    token: str, title: str, body: str | None, data: dict[str, str] | None = None
) -> None:
    """Kirim satu pesan ke satu token perangkat.

    Raise PushTokenInvalid bila FCM menyatakan token tidak terdaftar lagi,
    supaya pemanggil bisa menghapusnya dari database.
    """
    settings = get_settings()
    message: dict = {
        "token": token,
        "notification": {"title": title[:200], "body": (body or "")[:500]},
        "android": {"priority": "high"},
    }
    if data:
        message["data"] = {k: str(v) for k, v in data.items()}
    resp = httpx.post(
        f"https://fcm.googleapis.com/v1/projects/{settings.fcm_project_id}/messages:send",
        headers={"Authorization": f"Bearer {_access_token()}"},
        json={"message": message},
        timeout=_TIMEOUT,
    )
    if resp.status_code in (400, 404) and "UNREGISTERED" in resp.text:
        raise PushTokenInvalid(token)
    if resp.status_code == 400 and "registration token" in resp.text.lower():
        raise PushTokenInvalid(token)
    resp.raise_for_status()
