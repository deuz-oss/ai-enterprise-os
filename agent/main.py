"""AI Interview Fase 2 — LiveKit Agents worker (PRD "Berikutnya" §5).

Proses long-running TERPISAH dari backend FastAPI — paradigma pertama di
codebase AEOS (semua yang lain request/response). Join room LiveKit,
jalankan pipeline STT->LLM->TTS, kirim transkrip balik ke backend lewat
REST begitu selesai.

LLM/reasoning TETAP lewat endpoint OpenAI-compatible yang SAMA dipakai
fitur teks lain (AI_BASE_URL/AI_API_KEY/AI_MODEL). STT self-hosted (via
STT_BASE_URL ke faster-whisper-server). TTS **BUKAN** self-hosted --
dicoba `facebook/mms-tts-ind` self-hosted (service `tts-server/`) lebih
dulu, tapi kualitasnya dinilai jelek oleh Brian setelah didengar langsung
(2026-09-02), jadi diganti ke TTS OpenAI (`AI_BASE_URL` yang sama dengan
LLM) -- lihat `docs/02-product/PRD.md` §5 untuk riwayat keputusannya.

Agent TIDAK akses database/tenant-context langsung — cuma REST client ke
backend, pakai `invite_token` yang sama sebagai kredensial (diteruskan
lewat job/room dispatch metadata, lihat `backend/.../service.py::
start_voice_session`). Ini sengaja, bukan keterbatasan: `_score()`/
`set_tenant()` tetap satu-satunya sumber kebenaran di backend.

CATATAN KEJUJURAN: uji E2E 2026-09-26 dengan KANDIDAT SINTETIS (peserta
LiveKit yang memutar jawaban lisan hasil TTS, lihat PRD Fase 66) --
percakapan 2 pertanyaan lengkap, transkrip + offset, penilaian, rekaman,
dan penutupan sesi berjalan di Docker CPU. Uji itu menemukan & memperbaiki:
model STT default plugin (agen tak pernah mendengar kandidat), timeout STT,
model whisper dilepas saat idle, jawaban 2 kalimat terpotong (VAD). Belum
diuji: suara manusia sungguhan lewat mikrofon browser, dan latensi di GPU.
"""

from __future__ import annotations

import asyncio
import hashlib
import hmac
import logging
import os
import time
from pathlib import Path
from urllib.parse import urlparse

import httpx
from avatar import setup_avatar
from avatar_fallback import AvatarSettings, fetch_reference_image, wait_ready
from interview_flow import (
    ROLE_DISOWNED,
    InterviewFlow,
    TurnClock,
    build_instructions,
    count_answer_turns,
    format_transcript,
    last_candidate_turn,
)
from livekit import rtc
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    APIConnectOptions,
    JobContext,
    RunContext,
    cli,
    function_tool,
    get_job_context,
    inference,
    room_io,
)
from livekit.agents.voice.agent_session import SessionConnectOptions
from livekit.plugins import openai as lk_openai
from livekit.plugins import silero
from session_limits import TIME_UP_LINE, parse_max_minutes, retryable_status
from whisper_filter import parse_min_rms, parse_threshold
from whisper_stt import WhisperSTT

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("ai-interview-agent")

# Harus sama persis dengan `_VOICE_AGENT_NAME` di
# `backend/app/modules/ai_interview/service.py` — LiveKit mencocokkan
# dispatch eksplisit by name, bukan otomatis ke semua room.
AGENT_NAME = "ai-interview-agent"
# RPC dari browser kandidat: tombol "Bukan saya" (frontend AIInterviewVoiceCall).
DISOWN_RPC_METHOD = "aeos.disown_last_answer"

BACKEND_API_URL = os.environ.get("BACKEND_API_URL", "http://backend:8000/api/v1").rstrip("/")
LIVEKIT_URL = os.environ.get("LIVEKIT_URL", "")
# Kunci tanda tangan request agent -> backend (endpoint khusus agent:
# voice/context, voice/complete, voice/recording, voice/avatar-image). Sama
# dengan yang dipakai backend (`ai_interview.service.agent_signature`); kandidat tidak punya.
LIVEKIT_API_SECRET = os.environ.get("LIVEKIT_API_SECRET", "")
STT_BASE_URL = os.environ["STT_BASE_URL"]
# Bahasa dipaksa (bukan deteksi otomatis): Whisper lebih akurat untuk bahasa
# Indonesia kalau bahasanya diberi tahu, dan turn detector memakai bahasa
# ini untuk memilih cara menilai "kalimat sudah selesai atau belum".
STT_LANGUAGE = os.environ.get("STT_LANGUAGE") or "id"
# Model WAJIB eksplisit: default plugin openai 1.7 = "gpt-4o-mini-transcribe"
# (model OpenAI) yang ditolak faster-whisper-server self-hosted (500) --
# ditemukan uji E2E 2026-09-26: agen tidak pernah bisa mendengar kandidat
# sejak dependensi dipin ke 1.7. Sama dengan STT_MODEL backend & stt-server.
STT_MODEL = os.environ.get("STT_MODEL") or "Systran/faster-whisper-small"
# Batas waktu STT per ucapan. Default LiveKit 10 dtk + ulang 3x: whisper di
# CPU butuh >10 dtk untuk jawaban ~12 dtk, jadi tiap jawaban ditranskripsi
# ULANG sampai 4x (uji E2E: jeda 78 dtk sebelum pertanyaan berikutnya).
STT_TIMEOUT_SEC = float(os.environ.get("STT_TIMEOUT_SEC") or 60)
# Segmen dengan no_speech_prob >= ambang ini dibuang sebagai halusinasi
# Whisper ("Terima kasih kerana menonton." dari hening/derau), lihat
# whisper_filter.py. Kalibrasi ulang bila STT_MODEL diganti.
STT_NO_SPEECH_THRESHOLD = parse_threshold(os.environ.get("STT_NO_SPEECH_THRESHOLD"))
# Potongan VAD lebih pelan dari ini tidak dikirim ke Whisper (derau yang
# memicu VAD -> halusinasi), lihat whisper_filter.DEFAULT_MIN_RMS. 0 = mati.
STT_MIN_RMS = parse_min_rms(os.environ.get("STT_MIN_RMS"))
# Kalibrasi: catat statistik per segmen STT (angka saja, tanpa teks) ke log.
STT_LOG_STATS = (os.environ.get("STT_LOG_STATS") or "").lower() in ("1", "true", "yes")
# Hening (dtk) yang mengakhiri satu segmen ucapan untuk STT. Default silero
# 0.55: jeda antarkalimat memecah jawaban jadi beberapa segmen yang
# ditranskripsi terpisah; dengan STT CPU, transkrip segmen terakhir baru tiba
# SETELAH giliran dianggap selesai -> LLM hanya melihat kalimat pertama dan
# pindah pertanyaan (uji E2E 2026-09-26). 1.2 = jeda antarkalimat tetap satu
# segmen.
VAD_MIN_SILENCE = float(os.environ.get("VAD_MIN_SILENCE") or 1.2)
# Jeda tambahan (dtk) sebelum giliran kandidat dianggap selesai.
ENDPOINTING_MIN_DELAY = float(os.environ.get("ENDPOINTING_MIN_DELAY") or 1.0)
ENDPOINTING_MAX_DELAY = float(os.environ.get("ENDPOINTING_MAX_DELAY") or 6.0)
# SENGAJA sama dengan backend's AI_BASE_URL/AI_API_KEY/AI_MODEL -- LLM
# TIDAK self-hosted terpisah, lihat catatan strategi AI di PRD §14. TTS
# JUGA lewat endpoint ini sekarang (lihat docstring di atas) -- bukan
# base_url terpisah lagi.
LLM_BASE_URL = os.environ["AI_BASE_URL"]
LLM_API_KEY = os.environ.get("AI_API_KEY") or "not-needed"
# AI_AGENT_MODEL opsional: model khusus agen suara. Simulasi alur Fase 4
# (2026-09-25, 6 run/model): gpt-4o-mini kadang mengarang pertanyaan atau
# bertanya susulan tanpa izin tool (4/6 bersih); gpt-4.1-mini 6/6 bersih.
LLM_MODEL = os.environ.get("AI_AGENT_MODEL") or os.environ.get("AI_MODEL") or "gpt-4o-mini"
TTS_MODEL = os.environ.get("AI_TTS_MODEL", "gpt-4o-mini-tts")
# Suara bawaan perempuan (persona bawaan "Sari"); dulu "ash" (laki-laki)
# sehingga tidak cocok dengan nama pewawancara. Uji 2026-11-30: kandidat menilai
# suara "seperti robot" -- instruksi diperjelas (aksen Indonesia asli, tempo,
# jeda, intonasi bertanya). Bisa diganti lewat AI_TTS_VOICE / AI_TTS_INSTRUCTIONS.
TTS_VOICE = os.environ.get("AI_TTS_VOICE", "coral")
TTS_INSTRUCTIONS = os.environ.get("AI_TTS_INSTRUCTIONS") or (
    "Voice: a friendly native Indonesian HR interviewer from Jakarta, speaking Bahasa "
    "Indonesia with a natural Indonesian accent (not an English or Malay accent). "
    "Tone: warm, calm, encouraging, conversational -- like a real phone interview, not "
    "reading a script. Pacing: relaxed and unhurried, with short natural pauses between "
    "sentences and after commas. Intonation: rise gently at the end of questions; avoid "
    "a flat, monotone, or robotic delivery. Pronounce Indonesian words, names, and "
    "numbers the way Indonesians say them."
)
# Avatar video PoC (avatar.py): AVATAR_PROVIDER=none (default, voice-only) |
# self (avatar-worker/). Gagal apa pun -> voice-only, lihat avatar_fallback.py.
AVATAR = AvatarSettings.from_env(os.environ)


def _agent_headers(token: str) -> dict[str, str]:
    sig = hmac.new(LIVEKIT_API_SECRET.encode(), token.encode(), hashlib.sha256).hexdigest()
    return {"X-Agent-Signature": sig}


def _recording_allowed() -> bool:
    """Rekaman HANYA kalau servernya self-hosted. Perekam bawaan LiveKit
    Agents mengunggah audio ke LiveKit Cloud bila LIVEKIT_URL mengarah ke
    *.livekit.cloud atau LIVEKIT_OBSERVABILITY_URL diisi -- rekaman suara
    kandidat (data biometrik, UU PDP) tidak boleh keluar ke pihak ketiga."""
    if os.environ.get("LIVEKIT_OBSERVABILITY_URL"):
        return False
    host = (urlparse(LIVEKIT_URL).hostname or "").lower()
    return not host.endswith("livekit.cloud")


class InterviewAgent(Agent):
    """Satu instance per sesi interview. Fase 4 roadmap: alur terstruktur --
    LLM hanya melihat satu pertanyaan aktif lewat tool `next_question`,
    kuota pertanyaan susulan & syarat penutupan dijaga `InterviewFlow`
    (lihat interview_flow.py untuk alasannya)."""

    def __init__(self, *, token: str, context: dict) -> None:
        super().__init__(instructions=build_instructions(context))
        self._token = token
        self.flow = InterviewFlow(
            questions=list(context.get("questions") or []),
            interviewer_name=(context.get("interviewer_name") or "").strip() or "Sari",
            candidate_first_name=(context.get("candidate_first_name") or "").strip(),
            position=(context.get("position") or "").strip(),
        )
        self.submitted = False
        # Waktu mulai bicara per item + awal rekaman -> offset per baris
        # transkrip, untuk "dengar bukti" di halaman review.
        self.clock = TurnClock()
        self.recording_t0: float | None = None
        # Tombol "Bukan saya" (suara latar terbaca sebagai jawaban): item
        # riwayat yang ditandai kandidat, dan pertanyaan aktif saat tiap
        # giliran kandidat diucapkan (untuk memundurkan alur).
        self.disowned: set[str] = set()
        # end_interview diterima / batas waktu: penutup sedang diucapkan.
        self.ended = False
        self.turn_question: dict[str, int] = {}

    def _user_turns(self) -> int:
        """Jumlah giliran kandidat yang dihitung sebagai jawaban (penjagaan
        "sudah dijawab"). Tidak dihitung: giliran "Bukan saya", dan sela
        pendek yang memotong ucapan pewawancara (lihat count_answer_turns)."""
        return count_answer_turns(
            [
                (
                    getattr(item, "role", None) or "",
                    getattr(item, "text_content", None) or "",
                    bool(getattr(item, "interrupted", False)),
                    getattr(item, "id", ""),
                )
                for item in self.session.history.items
            ],
            self.disowned,
        )

    def role_of(self, item) -> str:
        role = getattr(item, "role", None) or ""
        if role == "user" and getattr(item, "id", "") in self.disowned:
            return ROLE_DISOWNED
        return role

    def disown_last_turn(self) -> str | None:
        """Tandai giliran kandidat terakhir bukan suaranya. Kembalikan
        instruksi untuk LLM, atau None bila tidak ada yang ditandai."""
        items = self.session.history.items
        ids = last_candidate_turn(
            [
                (getattr(i, "id", ""), self.role_of(i), getattr(i, "text_content", None) or "")
                for i in items
            ]
        )
        if not ids:
            return None
        self.disowned.update(ids)
        question = self.turn_question.get(ids[0], self.flow.index)
        return self.flow.disown(question, len(items), self._user_turns())

    @function_tool
    async def next_question(self) -> str:
        """Ambil pertanyaan interview berikutnya. Panggil setelah menyapa
        kandidat, dan setiap kali jawaban untuk pertanyaan aktif sudah cukup."""
        return self.flow.next_question(len(self.session.history.items), self._user_turns())

    @function_tool
    async def request_follow_up(self) -> str:
        """Minta izin mengajukan SATU pertanyaan susulan untuk pertanyaan
        aktif, bila jawaban kandidat kabur atau kurang contoh konkret."""
        return self.flow.request_follow_up(self._user_turns())

    @function_tool
    async def end_interview(
        self, context: RunContext, candidate_requested_stop: bool = False
    ) -> str:
        """Panggil SETELAH semua pertanyaan diajukan DAN kandidat sudah
        ditawari bertanya (sesi tanya jawab dari next_question) dan tidak punya
        pertanyaan lagi -- menandai percakapan selesai, memicu penilaian, lalu
        mengucapkan penutup yang diberikan tool ini. `candidate_requested_stop=true`
        hanya bila kandidat sendiri minta berhenti di tengah jalan."""
        refusal = self.flow.end_refusal(candidate_requested_stop, self._user_turns())
        if refusal:
            return refusal
        transcript, offsets = _format_transcript(self.session, self)
        try:
            await _submit_transcript(self._token, transcript, offsets)
            self.submitted = True
        except Exception:  # noqa: BLE001 - jangan sampai kegagalan submit bikin agent macet
            logger.exception("Gagal mengirim transkrip ke backend untuk token %s", self._token)

        # Pola `EndCallTool` bawaan LiveKit: balasan tool (kalimat penutup)
        # diputar di speech handle yang SAMA, jadi job baru dimatikan setelah
        # handle itu selesai. Dulu `room.disconnect()` langsung di sini --
        # apa pun yang diucapkan setelah tool terpotong.
        self.ended = True
        context.speech_handle.add_done_callback(lambda _h: _close_job("interview_selesai"))
        return self.flow.closing_instruction(candidate_requested_stop)


def _close_job(reason: str) -> None:
    """Akhiri job DAN hapus room (pola EndCallTool LiveKit, delete_room=True)
    supaya kandidat ikut terputus. Tanpa hapus room halaman kandidat tetap
    "Panggilan berlangsung -- AI sedang mendengarkan" selamanya (room tidak
    pernah kosong selama kandidat di dalamnya); UI baru pindah ke "selesai"
    saat menerima Disconnected. Ditemukan saat uji di browser 2026-10-29.
    Callback shutdown jalan paralel SETELAH agen keluar room -- _finalize
    hanya memakai riwayat di memori & file lokal, jadi aman."""
    job_ctx = get_job_context()

    async def _delete_room(_reason: str) -> None:
        try:
            await job_ctx.delete_room()
        except Exception:  # noqa: BLE001
            logger.warning("Gagal menghapus room setelah interview selesai", exc_info=True)

    job_ctx.add_shutdown_callback(_delete_room)
    job_ctx.shutdown(reason=reason)


async def _fetch_context(token: str) -> dict:
    async with httpx.AsyncClient(timeout=10) as http:
        resp = await http.get(
            f"{BACKEND_API_URL}/ai-interview/session/{token}/voice/context",
            headers=_agent_headers(token),
        )
        resp.raise_for_status()
        return resp.json()


async def _fetch_avatar_image(token: str) -> bytes | None:
    """Foto avatar milik tenant sesi ini (diatur di Pengaturan AI Interview).
    None = worker memakai foto bawaan env -- gagal/timeout tidak menggagalkan
    interview (lihat avatar_fallback.fetch_reference_image)."""
    async with httpx.AsyncClient() as http:
        return await fetch_reference_image(
            http,
            f"{BACKEND_API_URL}/ai-interview/session/{token}/voice/avatar-image",
            headers=_agent_headers(token),
            timeout=5.0,
        )


async def _submit_transcript(
    token: str, transcript: str, offsets: list[float | None] | None = None
) -> None:
    async with httpx.AsyncClient(timeout=30) as http:
        resp = await http.post(
            f"{BACKEND_API_URL}/ai-interview/session/{token}/voice/complete",
            json={"transcript": transcript, "line_offsets": offsets},
            headers=_agent_headers(token),
        )
        resp.raise_for_status()


async def _upload_recording(token: str, path: Path) -> None:
    """Unggah rekaman sesi ke backend (disimpan di object storage), lalu
    HAPUS salinan lokal di agent -- rekaman biometrik tidak boleh
    menumpuk di disk worker. Dicoba 3x; gagal total tetap dihapus lokal
    (dicatat di log) daripada tersimpan tanpa kendali retensi."""
    try:
        data = path.read_bytes()
        if not data:
            return
        for attempt in range(3):
            try:
                async with httpx.AsyncClient(timeout=120) as http:
                    resp = await http.post(
                        f"{BACKEND_API_URL}/ai-interview/session/{token}/voice/recording",
                        content=data,
                        headers={**_agent_headers(token), "Content-Type": "audio/ogg"},
                    )
                if resp.status_code == 409:
                    return  # sudah tersimpan sebelumnya
                if resp.status_code < 400:
                    return
                if not retryable_status(resp.status_code):
                    # 413/422/401 dst.: percobaan ulang pasti gagal sama.
                    logger.error(
                        "Rekaman sesi ditolak backend (HTTP %d, %d byte) -- tidak dicoba "
                        "ulang, salinan lokal dihapus",
                        resp.status_code,
                        len(data),
                    )
                    return
                logger.warning(
                    "Upload rekaman percobaan %d gagal: HTTP %d", attempt + 1, resp.status_code
                )
            except Exception:  # noqa: BLE001 - jaringan/timeout: layak dicoba ulang
                logger.warning("Upload rekaman percobaan %d gagal", attempt + 1, exc_info=True)
            await asyncio.sleep(2 * (attempt + 1))
        logger.error("Rekaman sesi tidak terunggah setelah 3 percobaan -- salinan lokal dihapus")
    finally:
        path.unlink(missing_ok=True)


def _format_transcript(
    session: AgentSession, agent: InterviewAgent
) -> tuple[str, list[float | None]]:
    items = [
        (
            agent.role_of(item),
            getattr(item, "text_content", None) or "",
            agent.clock.starts.get(getattr(item, "id", "")),
        )
        for item in session.history.items
    ]
    return format_transcript(items, agent.flow.markers, agent.recording_t0)


# Durasi maksimum satu sesi suara (menit), lihat session_limits.py.
MAX_INTERVIEW_MINUTES = parse_max_minutes(os.environ.get("AI_INTERVIEW_MAX_MINUTES"))

# Batas waktu _finalize setelah sesi selesai (default LiveKit 10 dtk).
# Harus melebihi kasus terburuk unggah rekaman (3 percobaan x 120 dtk + jeda)
# + kirim transkrip: proses yang dibunuh di tengah percobaan tidak sempat
# menjalankan `finally` di _upload_recording, jadi rekaman suara kandidat
# tertinggal di disk worker.
SHUTDOWN_PROCESS_TIMEOUT = float(os.environ.get("AGENT_SHUTDOWN_TIMEOUT") or 450)

server = AgentServer(shutdown_process_timeout=SHUTDOWN_PROCESS_TIMEOUT)


@server.rtc_session(agent_name=AGENT_NAME)
async def entrypoint(ctx: JobContext) -> None:
    token = ctx.job.metadata
    if not token:
        logger.error("Job tanpa metadata (invite_token) -- keluar tanpa mulai sesi")
        return

    context = await _fetch_context(token)

    session = AgentSession(
        stt=WhisperSTT(
            base_url=STT_BASE_URL,
            model=STT_MODEL,
            language=STT_LANGUAGE,
            no_speech_threshold=STT_NO_SPEECH_THRESHOLD,
            min_rms=STT_MIN_RMS,
            log_stats=STT_LOG_STATS,
        ),
        llm=lk_openai.LLM(base_url=LLM_BASE_URL, api_key=LLM_API_KEY, model=LLM_MODEL),
        tts=lk_openai.TTS(
            base_url=LLM_BASE_URL,
            api_key=LLM_API_KEY,
            model=TTS_MODEL,
            voice=TTS_VOICE,
            instructions=TTS_INSTRUCTIONS,
        ),
        vad=silero.VAD.load(min_silence_duration=VAD_MIN_SILENCE),
        conn_options=SessionConnectOptions(
            stt_conn_options=APIConnectOptions(max_retry=1, timeout=STT_TIMEOUT_SEC)
        ),
        # Roadmap Fase 1 #4. Dulu hanya VAD: begitu kandidat diam sesaat
        # (wajar saat berpikir di tengah jawaban interview), AI langsung
        # memotong. Turn detector menilai dari ISI kalimat apakah kandidat
        # memang sudah selesai bicara. `version="v1-mini"` DIPAKSA: model
        # lokal (~108 MB, mendukung "id"); tanpa ini library memilih "v1"
        # yang lewat gateway LiveKit Cloud di mode dev -- Aeos self-hosted.
        # (Plugin lama `livekit.plugins.turn_detector` deprecated di 1.7.)
        turn_handling={
            "turn_detection": inference.TurnDetector(version="v1-mini"),
            # Lebih sabar dari default (0.5/3.0 dtk): interview = jawaban
            # panjang dengan jeda berpikir, beda dari percakapan CS singkat.
            # max_delay = batas tunggu saat model menilai kalimat belum usai.
            # Bersama VAD_MIN_SILENCE menentukan berapa lama kandidat boleh
            # diam sebelum dianggap selesai (~2 dtk). Bisa diatur tanpa rebuild.
            "endpointing": {
                "min_delay": ENDPOINTING_MIN_DELAY,
                "max_delay": ENDPOINTING_MAX_DELAY,
            },
        },
    )

    agent = InterviewAgent(token=token, context=context)

    record = _recording_allowed()
    if not record:
        logger.warning("LIVEKIT_URL mengarah ke LiveKit Cloud -- sesi TIDAK direkam")

    async def _finalize() -> None:
        """Jalan saat job selesai (kandidat menutup panggilan ATAU agent
        memanggil end_interview): tutup sesi supaya file rekaman selesai
        ditulis, kirim transkrip kalau belum terkirim (dulu interview yang
        diputus kandidat tidak pernah sampai ke backend), lalu unggah rekaman."""
        await session.aclose()
        # Transkrip parsial hanya dikirim bila kandidat sempat bicara; rekaman
        # disimpan dengan syarat yang sama (tanpa jawaban = tanpa rekaman).
        pending: tuple[str, list[float | None]] | None = None
        if not agent.submitted:
            transcript, offsets = _format_transcript(session, agent)
            if "Kandidat:" in transcript:
                pending = (transcript, offsets)
        keep = agent.submitted or pending is not None
        # Rekaman DULU, transkrip sesudahnya. Uji browser 2026-10-29: kandidat
        # menutup panggilan -> transkrip dikirim di sini, backend menilai
        # (dulu sinkron) lebih lama dari jendela shutdown, proses dibunuh
        # sebelum rekaman terunggah. Backend menerima rekaman selama status
        # bukan "diundang", jadi urutan ini aman.
        audio = Path(ctx.session_directory) / "audio.ogg"
        if record and audio.exists() and keep:
            await _upload_recording(token, audio)
        else:
            audio.unlink(missing_ok=True)
        if pending is not None:
            try:
                await _submit_transcript(token, *pending)
                agent.submitted = True
            except Exception:  # noqa: BLE001
                logger.exception("Gagal mengirim transkrip parsial saat sesi berakhir")

    ctx.add_shutdown_callback(_finalize)

    @session.on("user_state_changed")
    def _on_user_state(ev) -> None:
        if ev.new_state == "speaking":
            agent.clock.speaking("user", ev.created_at)

    @session.on("agent_state_changed")
    def _on_agent_state(ev) -> None:
        if ev.new_state == "speaking":
            agent.clock.speaking("assistant", ev.created_at)

    @session.on("conversation_item_added")
    def _on_item(ev) -> None:
        role = getattr(ev.item, "role", None)
        if role in ("user", "assistant"):
            agent.clock.item_added(ev.item.id, role)
        if role == "user":
            agent.turn_question[ev.item.id] = agent.flow.index

    avatar_link = None
    if AVATAR.enabled:
        # Sebelum session.start: output audio harus sudah final saat RoomIO
        # & perekam membungkusnya. None = voice-only (sudah dicatat di log).
        avatar_link = await setup_avatar(
            ctx,
            session,
            AVATAR,
            LIVEKIT_API_SECRET,
            reference_image=await _fetch_avatar_image(token),
        )

    started_at = time.time()
    await session.start(
        room=ctx.room,
        agent=agent,
        room_options=room_io.RoomOptions(),
        # Hanya audio (2 kanal: 0 = kandidat, 1 = pewawancara AI) ke file
        # lokal session_directory/audio.ogg; traces/log/transkrip ke cloud mati.
        record={"audio": record, "traces": False, "logs": False, "transcript": False},
    )
    # Titik nol rekaman (detik 0 file audio.ogg). Atribut privat LiveKit
    # 1.7 -- bila berubah, jatuh ke waktu sebelum sesi dimulai (selisih
    # biasanya < 1 dtk; UI memutar sedikit lebih awal).
    recorder = getattr(session, "_recorder_io", None)
    agent.recording_t0 = getattr(recorder, "recording_started_at", None) or started_at
    if avatar_link is not None:
        # Voice-only: sapaan otomatis menunggu kandidat berlangganan track
        # audio agen. Dengan avatar, audio langsung ke peserta avatar --
        # uji E2E 2026-10-23: kandidat yang masuk 50 dtk setelah avatar tidak
        # pernah mendengar sapaan & pertanyaan pertama. Tunggu kandidat dulu
        # (kind default tidak mencakup `agent`, jadi avatar tidak terhitung).
        # Dibatasi waktu: kandidat yang sudah pergi tidak boleh menahan job
        # & slot avatar. Aman diakhiri -- _finalize tidak mengirim transkrip
        # tanpa ucapan kandidat, dan rekaman lokal dihapus.
        if not await wait_ready(ctx.wait_for_participant(), AVATAR.candidate_timeout):
            logger.warning(
                "Kandidat tidak masuk dalam %.0f dtk -- sesi diakhiri",
                AVATAR.candidate_timeout,
            )
            ctx.shutdown(reason="kandidat_tidak_hadir")
            return

    if MAX_INTERVIEW_MINUTES > 0:

        async def _time_limit() -> None:
            await asyncio.sleep(MAX_INTERVIEW_MINUTES * 60)
            if agent.ended:
                return
            logger.warning(
                "Batas waktu interview %.0f menit tercapai -- sesi diakhiri",
                MAX_INTERVIEW_MINUTES,
            )
            agent.ended = True
            session.interrupt()
            try:
                await session.say(TIME_UP_LINE, allow_interruptions=False)
            finally:
                # Transkrip & rekaman dikirim _finalize seperti kandidat
                # menutup panggilan; room dihapus supaya halaman kandidat
                # pindah ke "selesai".
                _close_job("batas_waktu")

        timer = asyncio.create_task(_time_limit())

        async def _stop_timer(_reason: str) -> None:
            timer.cancel()

        ctx.add_shutdown_callback(_stop_timer)

    @ctx.room.local_participant.register_rpc_method(DISOWN_RPC_METHOD)
    async def _on_disown(data: rtc.RpcInvocationData) -> str:
        # Hanya kandidat (peserta biasa) -- bukan avatar/agen lain di room.
        caller = ctx.room.remote_participants.get(data.caller_identity)
        if caller is None or caller.kind != rtc.ParticipantKind.PARTICIPANT_KIND_STANDARD:
            raise rtc.RpcError(rtc.RpcError.ErrorCode.APPLICATION_ERROR, "bukan kandidat")
        instruction = agent.disown_last_turn()
        if instruction is None:
            return "noop"
        logger.info("Kandidat menandai jawaban terakhir bukan suaranya")
        session.interrupt()
        session.generate_reply(instructions=instruction)
        return "ok"

    # Pertanyaan pertama disisipkan kode (lihat InterviewFlow.opening_instruction).
    await session.generate_reply(
        instructions=agent.flow.opening_instruction(len(session.history.items))
    )


if __name__ == "__main__":
    cli.run_app(server)
