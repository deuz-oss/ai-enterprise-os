from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Nilai bawaan kode & contoh di .env.example -- tertulis di repo, jadi tidak
# boleh pernah dipakai di produksi (lihat guard di Settings & bootstrap).
DEFAULT_SECRET_KEY = "dev-secret-key-change-me"
INSECURE_SECRET_KEYS = frozenset({DEFAULT_SECRET_KEY, "change-me-generate-a-random-64-char-hex"})
DEFAULT_ADMIN_PASSWORD = "admin1234"
INSECURE_ADMIN_PASSWORDS = frozenset({DEFAULT_ADMIN_PASSWORD, "change-me-strong-password"})

# Root proyek (folder yang dibuka di VS Code). Semua path relatif
# (.env, data/, dll.) dihitung dari sini agar konsisten terlepas dari
# direktori kerja saat menjalankan uvicorn.
REPO_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", REPO_ROOT / ".env"), extra="ignore")

    project_name: str = "AI Enterprise OS"
    app_env: str = "dev"
    # internal = semua fitur aktif tanpa cek langganan (bawaan dev/test)
    # commercial = wajib langganan Opsi G (bawaan APP_ENV=production, lihat
    # `_billing_aktif_di_produksi`)
    app_mode: str = "internal"
    secret_key: str = DEFAULT_SECRET_KEY
    access_token_expire_minutes: int = 480
    cors_origins: str = "http://localhost:3000,http://localhost:5173"
    # Zona waktu jam kerja untuk menghitung keterlambatan clock-in terhadap
    # jam mulai shift (jam shift disimpan sebagai jam dinding lokal).
    attendance_timezone: str = "Asia/Jakarta"
    # Anti-curang absensi mobile. Lokasi palsu (mock location yang dilaporkan
    # HP) ditolak; perpindahan lebih cepat dari batas ini sejak absen terakhir
    # ditandai sebagai anomali (tidak ditolak, HR yang menilai).
    attendance_reject_mock_location: bool = True
    attendance_max_speed_kmh: float = 250.0

    # Pengenalan wajah saat clock-in. "" = nonaktif (perilaku lama).
    # "compreface" = server CompreFace milik sendiri (self-hosted), selfie
    # tidak dikirim ke layanan pihak ketiga. Mode "flag" hanya menandai
    # wajah tidak cocok; "block" menolak clock-in.
    face_recognition_provider: str = ""
    face_recognition_url: str | None = None
    face_recognition_api_key: str | None = None
    face_match_threshold: float = 0.9
    face_recognition_mode: str = "flag"

    # Notifikasi push Firebase Cloud Messaging (HTTP v1). Kosong = nonaktif.
    # FCM_SERVICE_ACCOUNT_FILE = path file JSON service account Firebase.
    fcm_project_id: str | None = None
    fcm_service_account_file: str | None = None

    admin_email: str = "admin@example.com"
    admin_password: str = DEFAULT_ADMIN_PASSWORD

    # Akun pengelola SaaS (tanpa tenant) — dibuat otomatis saat start.
    platform_admin_email: str = "platform@example.com"
    platform_admin_password: str | None = None

    # Rate limit login (sliding window per proses, kunci IP|email)
    login_rate_limit_max: int = 5
    login_rate_limit_window_sec: int = 300
    # Token reset password (satu kali pakai, dikirim via admin secara out-of-band)
    password_reset_ttl_min: int = 30
    # Rate limit endpoint reset password (per IP)
    reset_rate_limit_max: int = 10

    # Folder untuk semua data lokal (database SQLite & dokumen upload),
    # relatif terhadap root proyek.
    data_dir: str = "./data"

    # None/"" => mode lokal: SQLite di <data_dir>/aeos.db dan file di <data_dir>/uploads.
    # Saat Docker Compose, env dioverride ke PostgreSQL + MinIO.
    database_url: str | None = None
    storage_endpoint: str | None = None
    # Host object storage yang bisa dijangkau BROWSER, khusus untuk
    # menandatangani presigned URL (tanda tangan S3 mengikat hostname).
    # Tanpa ini URL unduhan menunjuk ke host internal Docker (mis.
    # http://minio:9000) yang tidak bisa dibuka pengguna. Kosong = pakai
    # storage_endpoint (cocok bila endpoint-nya memang publik).
    storage_public_endpoint: str | None = None
    storage_access_key: str | None = None
    storage_secret_key: str | None = None
    storage_bucket: str = "documents"

    # Layanan LLM dengan API kompatibel OpenAI (OpenAI, vLLM, Ollama /v1, dll).
    # AI_BASE_URL kosong => seluruh fitur AI nonaktif (endpoint memberi 503).
    ai_base_url: str | None = None
    ai_api_key: str | None = None
    ai_model: str = "gpt-4o-mini"
    # Model khusus penilaian AI Interview (roadmap Fase 1 #7: uji A/B mis.
    # Sahabat-AI/SEA-LION via endpoint OpenAI-compatible yang sama). Kosong =
    # pakai AI_MODEL. Model yang benar-benar dipakai tercatat per respons
    # (`ai_interview_responses.ai_model`) supaya hasil A/B bisa dibandingkan.
    ai_scoring_model: str | None = None
    # Roadmap Fase 5: jumlah penilaian independen per interview. Skor akhir =
    # rata-rata; kriteria yang hasilnya berbeda jauh antar-run ditandai tidak
    # stabil untuk reviewer. 1 = matikan (hemat biaya LLM, tanpa cek).
    ai_interview_scoring_runs: int = 2
    ai_embedding_model: str = "text-embedding-3-small"

    # AI Interview Fase 2 — percakapan suara real-time (PRD "Berikutnya" §5).
    # LIVEKIT_URL kosong => fitur voice interview nonaktif (endpoint
    # /voice/start memberi 503), sama pola dengan AI_BASE_URL. LLM tetap
    # lewat ai_base_url di atas -- SENGAJA tidak ada model/key terpisah di
    # sini. TTS JUGA lewat ai_base_url/ai_api_key (OpenAI) -- diuji coba
    # self-hosted (facebook/mms-tts-ind) lebih dulu, tapi kualitas suaranya
    # dinilai jelek oleh Brian setelah didengar langsung (2026-09-02), jadi
    # diganti ke TTS OpenAI. Cuma STT (stt_base_url, faster-whisper) yang
    # tetap self-hosted.
    livekit_url: str | None = None
    # URL LiveKit yang dibuka BROWSER kandidat. `livekit_url` dipakai backend
    # memanggil API LiveKit (di Docker: host internal ws://livekit:7880 yang
    # tidak bisa dijangkau browser). Uji E2E 2026-09-26: voice/start dulu
    # mengembalikan host internal -> kandidat sungguhan tidak bisa terhubung.
    # Kosong = pakai livekit_url (setup tanpa Docker).
    livekit_public_url: str | None = None
    livekit_api_key: str | None = None
    livekit_api_secret: str | None = None
    stt_base_url: str | None = None
    # Model yang diminta ke faster-whisper-server untuk transkripsi jawaban
    # mode rekaman (samakan dgn STT_MODEL di docker-compose).
    stt_model: str = "Systran/faster-whisper-small"
    # Segmen dengan no_speech_prob >= ambang ini = halusinasi Whisper dari
    # hening/derau ("Terima kasih kerana menonton."), dibuang. Kalibrasi
    # faster-whisper-small 2026-10-29: ucapan 0.01-0.47, non-ucapan 0.78-0.92.
    # Samakan dengan STT_NO_SPEECH_THRESHOLD agen; kalibrasi ulang bila model
    # diganti. >= 1 = filter mati. Kosong = 0.6 (service._NO_SPEECH_DEFAULT).
    stt_no_speech_threshold: float | None = None

    # Integrasi tanda tangan elektronik. Nilai ESIGN_PROVIDER:
    # "" (nonaktif) | "sandbox" (simulasi lokal) | "privy" (PrivyID produksi)
    esign_provider: str = ""
    privy_api_url: str | None = None
    privy_merchant_key: str | None = None
    privy_username: str | None = None
    privy_password: str | None = None
    # Rahasia bersama untuk verifikasi header webhook dari penyedia TTE.
    esign_webhook_secret: str | None = None

    # Email notifikasi (mis. keputusan cuti). SMTP_HOST kosong => nonaktif.
    # Kirim berjalan fire-and-forget di thread terpisah, best-effort.
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_user: str | None = None
    smtp_password: str | None = None
    smtp_from: str | None = None

    # e-Faktur DJP (PRD v3.0). Kosong = simulasi (draft PDF lokal).
    efaktur_provider: str = ""  # "" | "djponline" | "sandbox"
    efaktur_api_url: str | None = None
    efaktur_api_key: str | None = None
    efaktur_npkp: str | None = None
    efaktur_retry_max: int = 3

    # Fase 47 -- sync Gmail/Google Calendar ke Activity lead (per-user,
    # dipicu manual per lead -- TIDAK ada scheduler background di codebase
    # ini). GOOGLE_OAUTH_CLIENT_ID kosong => fitur nonaktif (endpoint 503),
    # sama pola dengan AI_BASE_URL/SMTP_HOST. Perlu OAuth app didaftarkan
    # sendiri di Google Cloud Console -- di luar cakupan kode ini.
    google_oauth_client_id: str | None = None
    google_oauth_client_secret: str | None = None
    google_oauth_redirect_uri: str | None = None

    # Gateway pembayaran Opsi G (Fase 28). "" (nonaktif) | "sandbox" | "xendit".
    payment_provider: str = ""
    xendit_api_key: str | None = None
    # Xendit verifikasi webhook via header X-Callback-Token dibanding token
    # statis (BUKAN HMAC-of-body seperti esign_webhook_secret) -- lihat
    # `billing/router.py::_verify_xendit_token`.
    xendit_webhook_token: str | None = None
    # Public key Xendit untuk tokenisasi kartu DI BROWSER (Xendit.js) --
    # nomor kartu/CVV dikirim browser langsung ke Xendit, tidak pernah lewat
    # backend Aeos. Aman diekspos ke frontend (bukan secret key).
    xendit_public_key: str | None = None

    # Billing Opsi G lanjutan (docs/03-architecture/billing-opsi-g-completion.md).
    # Diskon tahunan: None (default) = paket tahunan TIDAK ditawarkan sama
    # sekali (gagal tertutup sampai besaran diskon diputuskan, K1). 0 =
    # tahunan tersedia tanpa diskon (pilihan sadar). Valid 0 <= x < 100.
    billing_annual_discount_percent: Decimal | None = None
    # Flag penegakan renewal (K18). false = renewal hanya menerbitkan invoice
    # + notifikasi, akses tidak pernah dikunci. Bawaan true di produksi.
    billing_renewal_enforcement: bool = False
    billing_renewal_grace_days: int = 0
    # Toleransi cron renewal telat sebelum guard mengunci akses.
    billing_renewal_processing_days: int = 1
    billing_past_due_cancel_days: int = 30
    # None = tenant wajib mengisi ambang saat mengaktifkan auto-reload (K2).
    billing_auto_reload_default_threshold: Decimal | None = None
    # Identitas penjual (Aeos) di kwitansi resmi.
    aeos_seller_name: str | None = None
    aeos_seller_npwp: str | None = None
    aeos_seller_address: str | None = None
    aeos_seller_email: str | None = None
    aeos_seller_is_pkp: bool = False
    # Tarif PPN efektif (mis. 0.11), hanya dipakai bila AEOS_SELLER_IS_PKP=true.
    # Harga tier diperlakukan SUDAH termasuk PPN. Tidak di-hardcode (K5).
    billing_ppn_rate: Decimal | None = None

    # Validasi rekening bank karyawan (cek status/nama tersamar ke bank
    # sebelum payroll). "" (nonaktif) | "sandbox" | "api_co_id" (Rp50rb/bulan
    # flat, lihat app/core/bank_validation/). Provider bisa ditambah lagi
    # nanti (mis. `xendit`, yg sudah dikonfigurasi utk billing di atas & juga
    # punya produk Bank Name Validator) tanpa ubah logika bisnis -- tinggal
    # tambah adapter baru.
    bank_validation_provider: str = ""
    bank_validation_api_key: str | None = None

    @field_validator(
        "database_url",
        "storage_endpoint",
        "storage_access_key",
        "storage_secret_key",
        "ai_base_url",
        "ai_api_key",
        "livekit_url",
        "livekit_api_key",
        "livekit_api_secret",
        "stt_base_url",
        "stt_no_speech_threshold",
        "privy_api_url",
        "privy_merchant_key",
        "privy_username",
        "privy_password",
        "esign_webhook_secret",
        "platform_admin_password",
        "smtp_host",
        "smtp_user",
        "smtp_password",
        "smtp_from",
        "face_recognition_url",
        "face_recognition_api_key",
        "fcm_project_id",
        "fcm_service_account_file",
        "efaktur_api_url",
        "efaktur_api_key",
        "efaktur_npkp",
        "xendit_api_key",
        "xendit_webhook_token",
        "google_oauth_client_id",
        "google_oauth_client_secret",
        "google_oauth_redirect_uri",
        "bank_validation_api_key",
        "xendit_public_key",
        "billing_annual_discount_percent",
        "billing_auto_reload_default_threshold",
        "aeos_seller_name",
        "aeos_seller_npwp",
        "aeos_seller_address",
        "aeos_seller_email",
        "billing_ppn_rate",
        mode="before",
    )
    @classmethod
    def _empty_to_none(cls, v):
        """Env var kosong (mis. DATABASE_URL=) diperlakukan sebagai tidak disetel."""
        if isinstance(v, str) and v.strip() == "":
            return None
        return v

    @field_validator("billing_annual_discount_percent")
    @classmethod
    def _valid_annual_discount(cls, v: Decimal | None) -> Decimal | None:
        if v is not None and not (Decimal(0) <= v < Decimal(100)):
            raise ValueError("BILLING_ANNUAL_DISCOUNT_PERCENT harus 0 <= x < 100")
        return v

    @field_validator("billing_ppn_rate")
    @classmethod
    def _valid_ppn_rate(cls, v: Decimal | None) -> Decimal | None:
        if v is not None and not (Decimal(0) <= v < Decimal(1)):
            raise ValueError("BILLING_PPN_RATE adalah pecahan (mis. 0.11), 0 <= x < 1")
        return v

    @model_validator(mode="after")
    def _billing_aktif_di_produksi(self) -> "Settings":
        """Produksi menagih secara bawaan: APP_MODE=commercial dan penegakan
        renewal menyala kecuali env mengisinya sendiri. Dev/test tetap
        internal. Tenant yang tidak boleh ditagih (mis. tenant milik operator)
        diberi `billing_mode=internal` per tenant.
        """
        if self.app_env == "production":
            if "app_mode" not in self.model_fields_set:
                self.app_mode = "commercial"
            if "billing_renewal_enforcement" not in self.model_fields_set:
                self.billing_renewal_enforcement = True
        return self

    @model_validator(mode="after")
    def _no_placeholder_secret_in_production(self) -> "Settings":
        """Produksi menolak start dengan SECRET_KEY bawaan, contoh, atau kosong.

        Tanpa ini, env var yang lupa diisi membuat JWT ditandatangani kunci
        yang tertulis di repo -- siapa pun bisa memalsukan token admin (audit
        2026-11-11 Top-20 #6). Gagal keras saat start lebih baik daripada
        berjalan diam-diam.
        """
        if self.app_env == "production" and (
            self.secret_key in INSECURE_SECRET_KEYS or len(self.secret_key) < 32
        ):
            raise ValueError(
                "SECRET_KEY wajib diisi nilai acak minimal 32 karakter di produksi "
                "(mis. `openssl rand -hex 32`); nilai bawaan/contoh ditolak."
            )
        return self

    @property
    def admin_password_is_insecure(self) -> bool:
        """Password admin bawaan/contoh/terlalu pendek -- dicek bootstrap saat
        admin pertama dibuat di produksi."""
        return self.admin_password in INSECURE_ADMIN_PASSWORDS or len(self.admin_password) < 8

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def frontend_base_url(self) -> str:
        """Dipakai untuk redirect balik browser setelah OAuth callback
        (Fase 47) -- origin pertama di CORS_ORIGINS (yang sudah wajib diisi
        untuk dev/prod), bukan env var terpisah baru."""
        origins = self.cors_origin_list
        return origins[0] if origins else "http://localhost:5173"

    @property
    def data_root(self) -> Path:
        path = Path(self.data_dir)
        return path if path.is_absolute() else REPO_ROOT / path

    @property
    def effective_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        return f"sqlite:///{self.data_root / 'aeos.db'}"

    @property
    def uploads_root(self) -> Path:
        return self.data_root / "uploads"

    @property
    def storage_configured(self) -> bool:
        return bool(self.storage_endpoint and self.storage_access_key and self.storage_secret_key)

    @property
    def ai_configured(self) -> bool:
        return bool(self.ai_base_url)

    @property
    def voice_interview_configured(self) -> bool:
        # TTS lewat ai_base_url (OpenAI) sejak facebook/mms-tts-ind terbukti
        # kualitas suaranya kurang -- lihat catatan di atas field livekit_url.
        return bool(
            self.livekit_url
            and self.livekit_api_key
            and self.livekit_api_secret
            and self.stt_base_url
            and self.ai_configured
        )

    @property
    def esign_configured(self) -> bool:
        return self.esign_provider in ("sandbox", "privy")

    @property
    def payment_configured(self) -> bool:
        return self.payment_provider in ("sandbox", "xendit")

    @property
    def bank_validation_configured(self) -> bool:
        return self.bank_validation_provider in ("sandbox", "api_co_id")

    @property
    def face_recognition_enabled(self) -> bool:
        """Pengenalan wajah aktif bila penyedia dan URL server diisi."""
        return bool(self.face_recognition_provider and self.face_recognition_url)

    @property
    def push_enabled(self) -> bool:
        """Push FCM aktif bila project id dan file service account diisi."""
        return bool(self.fcm_project_id and self.fcm_service_account_file)

    @property
    def email_enabled(self) -> bool:
        """Notifikasi email aktif bila SMTP_HOST diisi."""
        return bool(self.smtp_host)

    @property
    def google_oauth_configured(self) -> bool:
        return bool(
            self.google_oauth_client_id
            and self.google_oauth_client_secret
            and self.google_oauth_redirect_uri
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()
