"""Pengenalan wajah untuk absensi mobile (pluggable).

Data wajah adalah data biometrik = data pribadi spesifik (UU 27/2022 PDP).
Karena itu penyedia bawaan adalah CompreFace yang dipasang di server milik
sendiri (self-hosted): selfie tidak dikirim ke layanan pihak ketiga. Tanpa
konfigurasi, fitur ini nonaktif dan absensi berjalan seperti dulu.
"""

import logging
from typing import Protocol

import httpx

from app.core.config import get_settings

logger = logging.getLogger(__name__)

_TIMEOUT = httpx.Timeout(10.0, connect=3.0)


class FaceServiceError(Exception):
    """Server pengenalan wajah gagal dihubungi atau menolak permintaan."""


class FaceProvider(Protocol):
    def enroll(self, subject: str, image: bytes, mime: str) -> None: ...

    def verify(self, subject: str, image: bytes, mime: str) -> float:
        """Kembalikan skor kemiripan 0..1 terhadap wajah terdaftar subject."""
        ...

    def delete(self, subject: str) -> None: ...


class CompreFaceProvider:
    """Klien REST CompreFace (https://github.com/exadel-inc/CompreFace).

    Satu subject per karyawan (id karyawan). Endpoint yang dipakai adalah
    layanan Recognition: tambah contoh wajah, verifikasi, hapus subject.
    """

    def __init__(self, base_url: str, api_key: str) -> None:
        self.base = base_url.rstrip("/") + "/api/v1/recognition"
        self.headers = {"x-api-key": api_key}

    def _post_image(self, url: str, image: bytes, mime: str, params: dict) -> dict:
        try:
            resp = httpx.post(
                url,
                params=params,
                headers=self.headers,
                files={"file": ("selfie.jpg", image, mime)},
                timeout=_TIMEOUT,
            )
        except httpx.HTTPError as exc:
            raise FaceServiceError("Server pengenalan wajah tidak dapat dihubungi") from exc
        if resp.status_code >= 400:
            raise FaceServiceError(f"Server pengenalan wajah menolak ({resp.status_code})")
        return resp.json()

    def enroll(self, subject: str, image: bytes, mime: str) -> None:
        # Hapus contoh lama dulu supaya pendaftaran ulang mengganti wajah.
        self.delete(subject)
        self._post_image(
            f"{self.base}/faces", image, mime, {"subject": subject, "det_prob_threshold": 0.8}
        )

    def verify(self, subject: str, image: bytes, mime: str) -> float:
        # Endpoint recognize mengembalikan subject terdekat per wajah; ambil
        # skor untuk subject karyawan ini (0 bila tidak muncul).
        data = self._post_image(
            f"{self.base}/recognize",
            image,
            mime,
            {"limit": 1, "prediction_count": 5, "det_prob_threshold": 0.8},
        )
        best = 0.0
        for face in data.get("result") or []:
            for cand in face.get("subjects") or []:
                if cand.get("subject") == subject:
                    best = max(best, float(cand.get("similarity") or 0.0))
        return best

    def delete(self, subject: str) -> None:
        try:
            resp = httpx.delete(
                f"{self.base}/faces",
                params={"subject": subject},
                headers=self.headers,
                timeout=_TIMEOUT,
            )
        except httpx.HTTPError as exc:
            raise FaceServiceError("Server pengenalan wajah tidak dapat dihubungi") from exc
        if resp.status_code >= 400 and resp.status_code != 404:
            raise FaceServiceError(f"Server pengenalan wajah menolak ({resp.status_code})")


def get_face_provider() -> FaceProvider | None:
    """Penyedia aktif sesuai setelan, atau None bila fitur nonaktif."""
    settings = get_settings()
    if not settings.face_recognition_enabled:
        return None
    if settings.face_recognition_provider == "compreface":
        return CompreFaceProvider(
            settings.face_recognition_url or "", settings.face_recognition_api_key or ""
        )
    logger.warning(
        "FACE_RECOGNITION_PROVIDER tidak dikenal: %s", settings.face_recognition_provider
    )
    return None
