"""Router AI Interview (PRD v3.1 Patch 4). Dua router terpisah:
`router` (staf, authenticated + RBAC, di-mount dengan guard lisensi
`recruitment` di `main.py`) dan `public_router` (kandidat via `invite_token`,
tanpa autentikasi sama sekali — mirror `payroll/router.py::public_router`)."""

from app.core.database import get_db
from app.core.permissions import AI_INTERVIEW_SETTINGS_ROLES, RECRUITMENT_ROLES
from app.core.ratelimit import get_limiter
from app.core.security import get_current_user, require_roles
from app.core.tenancy import get_request_meta
from app.modules.ai_interview import service
from app.modules.ai_interview.models import (
    AIInterviewResponseStatus,
    AIInterviewReviewStatus,
    AIInterviewTemplateStatus,
)
from app.modules.ai_interview.schemas import (
    AIInterviewInviteIn,
    AIInterviewInviteOut,
    AIInterviewResponseOut,
    AIInterviewReviewIn,
    AIInterviewSettingsOut,
    AIInterviewSettingsUpdate,
    AIInterviewTemplateCreate,
    AIInterviewTemplateOut,
    AIInterviewTemplateUpdate,
    AnswerIn,
    CalibrationOut,
    InterviewGuidelineOut,
    PublicInterviewSessionOut,
    RecordingUrlOut,
    RetentionRunOut,
    VoiceCompleteIn,
    VoiceContextOut,
    VoiceDisownIn,
    VoiceSessionOut,
    VoiceStartIn,
)
from fastapi import (
    APIRouter,
    BackgroundTasks,
    Depends,
    File,
    Form,
    Header,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

router = APIRouter(
    prefix="/ai-interview",
    tags=["ai-interview"],
    dependencies=[Depends(get_current_user), Depends(require_roles(*RECRUITMENT_ROLES))],
)


@router.post(
    "/templates", response_model=AIInterviewTemplateOut, status_code=status.HTTP_201_CREATED
)
def create_template(
    payload: AIInterviewTemplateCreate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    return service.templates_out(db, [service.create_template(db, payload, user)])[0]


@router.get("/templates", response_model=list[AIInterviewTemplateOut])
def list_templates(
    job_order_id: str | None = Query(None),
    status_filter: AIInterviewTemplateStatus | None = Query(None, alias="status"),
    db: Session = Depends(get_db),
):
    templates = service.list_templates(db, job_order_id=job_order_id, status=status_filter)
    return service.templates_out(db, templates)


@router.get("/guidelines/builtin", response_model=list[InterviewGuidelineOut])
def builtin_guidelines():
    """Aturan percakapan bawaan agen suara (Fase 4) -- ditampilkan di editor
    template supaya staf tahu apa yang sudah dijaga sistem."""
    return service.builtin_guidelines()


@router.get("/templates/{template_id}/calibration", response_model=CalibrationOut)
def template_calibration(template_id: str, db: Session = Depends(get_db)):
    """Fase 5: kesesuaian skor AI dengan keputusan reviewer per template."""
    return service.template_calibration(db, template_id)


@router.get("/templates/{template_id}", response_model=AIInterviewTemplateOut)
def get_template(template_id: str, db: Session = Depends(get_db)):
    return service.templates_out(db, [service.get_template(db, template_id)])[0]


@router.patch("/templates/{template_id}", response_model=AIInterviewTemplateOut)
def update_template(
    template_id: str, payload: AIInterviewTemplateUpdate, db: Session = Depends(get_db)
):
    return service.templates_out(db, [service.update_template(db, template_id, payload)])[0]


@router.post(
    "/templates/{template_id}/duplicate",
    response_model=AIInterviewTemplateOut,
    status_code=status.HTTP_201_CREATED,
)
def duplicate_template(
    template_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)
):
    """Salinan draft -- cara mengubah pertanyaan/kriteria template yang sudah dipakai."""
    return service.templates_out(db, [service.duplicate_template(db, template_id, user)])[0]


@router.post("/templates/{template_id}/invite", response_model=AIInterviewInviteOut)
def invite_candidates(
    template_id: str,
    payload: AIInterviewInviteIn,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    return service.invite_candidates(db, template_id, payload, user)


@router.get("/responses", response_model=list[AIInterviewResponseOut])
def list_responses(
    template_id: str | None = Query(None),
    candidate_id: str | None = Query(None),
    job_order_id: str | None = Query(None),
    status_filter: AIInterviewResponseStatus | None = Query(None, alias="status"),
    review_status: AIInterviewReviewStatus | None = Query(None),
    db: Session = Depends(get_db),
):
    responses = service.list_responses(
        db,
        template_id=template_id,
        candidate_id=candidate_id,
        job_order_id=job_order_id,
        status=status_filter,
        review_status=review_status,
    )
    return service.responses_out(db, responses)


@router.get("/responses/{response_id}", response_model=AIInterviewResponseOut)
def get_response(response_id: str, db: Session = Depends(get_db)):
    return service.responses_out(db, [service.get_response(db, response_id)])[0]


@router.post("/responses/{response_id}/score", response_model=AIInterviewResponseOut)
def score_response(response_id: str, db: Session = Depends(get_db)):
    """Trigger ulang scoring manual (auto-scoring saat submit gagal, atau mau dinilai ulang)."""
    return service.score_response(db, response_id)


@router.post("/responses/{response_id}/review", response_model=AIInterviewResponseOut)
def review_response(
    response_id: str,
    payload: AIInterviewReviewIn,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Gate wajib — skor AI tidak dianggap final di UI manapun sebelum endpoint ini dipanggil.
    Fase 5: boleh sekaligus memindahkan kandidat di pipeline (`placement_status`)."""
    response = service.review_response(db, user, response_id, payload)
    return service.responses_out(db, [response])[0]


@router.get("/responses/{response_id}/recording-url", response_model=RecordingUrlOut)
def get_recording_url(
    response_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)
):
    """Link putar rekaman sesi suara (kedaluwarsa 15 menit, akses diaudit)."""
    return RecordingUrlOut(
        url=service.recording_url(db, user, response_id),
        expires_in_seconds=service.RECORDING_URL_TTL_SECONDS,
    )


@router.get("/responses/{response_id}/video-url", response_model=RecordingUrlOut)
def get_video_url(response_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    """Link putar rekaman video kandidat (kedaluwarsa 15 menit, akses diaudit)."""
    return RecordingUrlOut(
        url=service.video_url(db, user, response_id),
        expires_in_seconds=service.RECORDING_URL_TTL_SECONDS,
        channels=[],
    )


@router.get(
    "/responses/{response_id}/answers/{question_id}/audio-url", response_model=RecordingUrlOut
)
def get_answer_audio_url(
    response_id: str,
    question_id: str,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Link putar rekaman satu jawaban (mode rekaman). Akses diaudit."""
    return RecordingUrlOut(
        url=service.answer_audio_url(db, user, response_id, question_id),
        expires_in_seconds=service.RECORDING_URL_TTL_SECONDS,
        channels=["Kandidat"],
    )


@router.post("/responses/{response_id}/resend-invite", response_model=AIInterviewResponseOut)
def resend_invite(response_id: str, db: Session = Depends(get_db)):
    return service.resend_invite(db, response_id)


# ---------- Fase 0: retensi data (UU PDP) ----------


@router.get("/settings", response_model=AIInterviewSettingsOut)
def get_settings_view(db: Session = Depends(get_db)):
    return service.get_interview_settings(db)


@router.put(
    "/settings",
    response_model=AIInterviewSettingsOut,
    dependencies=[Depends(require_roles(*AI_INTERVIEW_SETTINGS_ROLES))],
)
def update_settings(
    payload: AIInterviewSettingsUpdate,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Masa retensi = keputusan kepatuhan, bukan operasional rekrutmen harian."""
    return service.update_interview_settings(db, user, payload)


# ---------- Foto avatar pewawancara AI per tenant ----------

_AVATAR_CONSENT_DETAIL = "Konfirmasi izin pemakaian foto wajib dicentang"
_NO_STORE = {"Cache-Control": "no-store"}


@router.put(
    "/settings/avatar-image",
    response_model=AIInterviewSettingsOut,
    dependencies=[Depends(require_roles(*AI_INTERVIEW_SETTINGS_ROLES))],
)
def upload_avatar_image(
    file: UploadFile | None = File(None),
    consent: str = Form(""),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Ganti wajah avatar pewawancara AI tenant ini. `consent` = pengunggah
    menyatakan berhak memakai foto tsb (wajah orang = data pribadi).
    Sengaja `def` (threadpool): dekode Pillow + DB sync tidak boleh
    memblokir event loop."""
    if consent.strip().lower() != "true":
        raise HTTPException(status_code=422, detail=_AVATAR_CONSENT_DETAIL)
    if file is None:
        raise HTTPException(status_code=422, detail="Pilih file foto terlebih dahulu.")
    # Baca paling banyak batas + 1 byte: cukup untuk tahu "terlalu besar"
    # tanpa memuat file raksasa ke memori.
    data = file.file.read(service.AVATAR_IMAGE_MAX_BYTES + 1)
    return service.set_avatar_image(db, user, data=data, content_type=file.content_type or "")


@router.delete(
    "/settings/avatar-image",
    response_model=AIInterviewSettingsOut,
    dependencies=[Depends(require_roles(*AI_INTERVIEW_SETTINGS_ROLES))],
)
def delete_avatar_image(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return service.remove_avatar_image(db, user)


@router.get(
    "/settings/avatar-image",
    response_class=Response,
    dependencies=[Depends(require_roles(*AI_INTERVIEW_SETTINGS_ROLES))],
)
def get_avatar_image(db: Session = Depends(get_db)):
    data = service.get_avatar_image(db)
    if data is None:
        raise HTTPException(status_code=404, detail="Foto avatar belum diunggah")
    return Response(content=data, media_type="image/jpeg", headers=_NO_STORE)


@router.post(
    "/retention/run",
    response_model=RetentionRunOut,
    dependencies=[Depends(require_roles(*AI_INTERVIEW_SETTINGS_ROLES))],
)
def run_retention(db: Session = Depends(get_db)):
    """Jalankan pembersihan retensi sekarang (juga otomatis tiap daftar respons dibuka)."""
    return RetentionRunOut(purged=service.purge_expired_responses(db))


# ---------- Sisi kandidat — publik, tanpa autentikasi ----------

public_router = APIRouter(prefix="/ai-interview/session", tags=["ai-interview-public"])

# Dua kelas batas (dulu satu bucket 30/jam per IP untuk semuanya):
# - "read" (GET sesi): halaman mode rekaman mem-polling status transkripsi
#   tiap ±2,5 dtk -> 30/jam habis dalam ~1 menit dan kandidat terkena 429
#   di tengah interview (ditemukan saat uji Fase 3 dgn faster-whisper asli).
# - "write" (persetujuan, unggah jawaban, mulai sesi suara): tetap ketat.
# Kunci = token + IP, bukan IP saja: beberapa kandidat dari satu jaringan
# kantor (IP publik sama) dulu saling menghabiskan jatah. Token 256-bit tidak
# bisa ditebak, jadi batas ini soal kewajaran beban, bukan anti-brute-force.
# "video": potongan rekaman kamera tiap ~10 detik (±360/jam per sesi).
_RATE_LIMITS = {"read": 1200, "write": 60, "video": 1200}
_SESSION_RATE_WINDOW_SEC = 3600


def _check_rate_limit(db: Session, token: str, kind: str = "write") -> None:
    ip, _ = get_request_meta()
    limiter = get_limiter(f"ai_interview_session_{kind}")
    key = f"{ip or 'unknown'}|{token[:16]}"
    allowed, retry_after = limiter.check(
        db, key, max_attempts=_RATE_LIMITS[kind], window_seconds=_SESSION_RATE_WINDOW_SEC
    )
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail="Terlalu banyak percobaan dari lokasi ini. Coba lagi nanti.",
            headers={"Retry-After": str(retry_after)},
        )
    limiter.hit(db, key, window_seconds=_SESSION_RATE_WINDOW_SEC)


@public_router.get("/{token}", response_model=PublicInterviewSessionOut)
def get_session(token: str, db: Session = Depends(get_db)):
    _check_rate_limit(db, token, "read")
    return service.get_session(db, token)


@public_router.post("/{token}/consent", status_code=status.HTTP_204_NO_CONTENT)
def give_consent(token: str, db: Session = Depends(get_db)):
    """Kandidat menyetujui ketentuan pemrosesan data (wajib sebelum mulai)."""
    _check_rate_limit(db, token)
    service.give_consent(db, token)


@public_router.post("/{token}/withdraw-consent", status_code=status.HTTP_204_NO_CONTENT)
def withdraw_consent(token: str, db: Session = Depends(get_db)):
    """Kandidat menarik persetujuan -- jawaban, transkrip & hasil AI dihapus."""
    _check_rate_limit(db, token)
    service.withdraw_consent(db, token)


@public_router.post("/{token}/start", status_code=status.HTTP_204_NO_CONTENT)
def start_session(token: str, db: Session = Depends(get_db)):
    service.start_session(db, token)


@public_router.post("/{token}/answer", status_code=status.HTTP_204_NO_CONTENT)
def submit_answer(token: str, payload: AnswerIn, db: Session = Depends(get_db)):
    service.submit_answer(db, token, payload)


@public_router.post("/{token}/submit", response_model=PublicInterviewSessionOut)
def submit_session(token: str, db: Session = Depends(get_db)):
    service.submit_session(db, token)
    return service.get_session(db, token)


# ---------- AI Interview Fase 2: percakapan suara real-time ----------


@public_router.post("/{token}/voice/start", response_model=VoiceSessionOut)
async def start_voice_session(
    token: str, payload: VoiceStartIn | None = None, db: Session = Depends(get_db)
):
    _check_rate_limit(db, token)
    return await service.start_voice_session(db, token, payload)


@public_router.post("/{token}/voice/disown", status_code=status.HTTP_204_NO_CONTENT)
def disown_voice_answer(token: str, payload: VoiceDisownIn, db: Session = Depends(get_db)):
    """Kandidat: "teks yang tertangkap itu bukan suara saya" (suara latar).
    Sinyal untuk reviewer, bukan pengubah transkrip/skor."""
    _check_rate_limit(db, token)
    service.disown_voice_answer(db, token, payload)


@public_router.get("/{token}/voice/context", response_model=VoiceContextOut)
def get_voice_context(
    token: str,
    db: Session = Depends(get_db),
    x_agent_signature: str | None = Header(default=None),
):
    """Khusus agent worker (bukan browser kandidat): memuat kriteria &
    bobot penilaian, jadi wajib tanda tangan agent -- dulu cukup token
    yang juga dipegang kandidat."""
    service.verify_agent_signature(token, x_agent_signature)
    return service.get_voice_context(db, token)


@public_router.get("/{token}/voice/avatar-image", response_class=Response)
def get_voice_avatar_image(
    token: str,
    db: Session = Depends(get_db),
    x_agent_signature: str | None = Header(default=None),
):
    """Khusus agent: foto avatar tenant pemilik sesi, diteruskan agent ke
    avatar-worker (worker tidak punya akses backend/DB). 404 = tenant belum
    punya foto -> worker memakai foto bawaan env."""
    service.verify_agent_signature(token, x_agent_signature)
    data = service.get_avatar_image_for_token(db, token)
    if data is None:
        raise HTTPException(status_code=404, detail="Tenant belum punya foto avatar")
    return Response(content=data, media_type="image/jpeg", headers=_NO_STORE)


@public_router.post("/{token}/voice/complete", response_model=PublicInterviewSessionOut)
def complete_voice_session(
    token: str,
    payload: VoiceCompleteIn,
    request: Request,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
    x_agent_signature: str | None = Header(default=None),
):
    """Khusus agent: dulu kandidat bisa mengirim transkrip karangan sendiri
    lewat endpoint ini lalu dinilai. Penilaian berjalan di latar belakang
    supaya agen tidak menunggu LLM (lihat service.score_voice_session)."""
    service.verify_agent_signature(token, x_agent_signature)
    response = service.complete_voice_session(db, token, payload.transcript, payload.line_offsets)
    db_dep = request.app.dependency_overrides.get(get_db, get_db)
    background.add_task(_run_voice_scoring, db_dep, str(response.id))
    return service.get_session(db, token)


def _run_voice_scoring(db_dep, response_id: str) -> None:
    gen = db_dep()
    db = next(gen)
    try:
        service.score_voice_session(db, response_id)
    finally:
        gen.close()


@public_router.post("/{token}/voice/recording", status_code=status.HTTP_204_NO_CONTENT)
async def upload_voice_recording(
    token: str,
    request: Request,
    db: Session = Depends(get_db),
    x_agent_signature: str | None = Header(default=None),
):
    """Khusus agent: unggah rekaman sesi (body = bytes audio mentah)."""
    service.verify_agent_signature(token, x_agent_signature)
    data = await _read_body_capped(request, service.MAX_RECORDING_BYTES)
    service.upload_voice_recording(
        db, token, data=data, content_type=request.headers.get("content-type", "")
    )


@public_router.post("/{token}/video/chunk", status_code=status.HTTP_204_NO_CONTENT)
async def upload_video_chunk(
    token: str,
    request: Request,
    seq: int = Query(ge=0, le=100_000),
    db: Session = Depends(get_db),
):
    """Kandidat: potongan rekaman video kamera ke-`seq` (body = bytes mentah)."""
    _check_rate_limit(db, token, "video")
    data = await _read_body_capped(request, service.MAX_VIDEO_CHUNK_BYTES)
    service.upload_video_chunk(
        db, token, seq=seq, data=data, content_type=request.headers.get("content-type", "")
    )


@public_router.post("/{token}/answers/{question_id}/audio", status_code=status.HTTP_202_ACCEPTED)
async def upload_answer_audio(
    token: str,
    question_id: str,
    request: Request,
    background: BackgroundTasks,
    duration_sec: float | None = Query(default=None, ge=0),
    db: Session = Depends(get_db),
):
    """Mode rekaman: unggah jawaban suara satu pertanyaan (body = bytes
    audio). Transkripsi berjalan di latar belakang; kandidat memantau
    statusnya lewat GET sesi (`recorded_answers`)."""
    _check_rate_limit(db, token)
    data = await _read_body_capped(request, service.MAX_ANSWER_AUDIO_BYTES)
    response, key = service.upload_answer_audio(
        db,
        token,
        question_id,
        data=data,
        content_type=request.headers.get("content-type", ""),
        duration_sec=duration_sec,
    )
    # Sesi DB task dibuat dari dependency get_db yang AKTIF (termasuk
    # override di test), bukan SessionLocal langsung -- sesi request sudah
    # ditutup saat background task berjalan.
    db_dep = request.app.dependency_overrides.get(get_db, get_db)
    background.add_task(_run_transcription, db_dep, str(response.id), question_id, key)
    return {"status": "processing"}


async def _read_body_capped(request: Request, limit: int) -> bytes:
    """Baca body dengan batas ukuran SELAMA streaming. Cek gap 2026-09-25:
    dulu `await request.body()` memuat seluruh body ke memori sebelum
    ukurannya dicek -- endpoint publik (cukup invite_token) bisa dikirimi
    body raksasa; produksi (Caddy) tidak punya batas body di depan."""
    declared = request.headers.get("content-length", "")
    if declared.isdigit() and int(declared) > limit:
        raise HTTPException(status_code=413, detail="Rekaman terlalu besar")
    buf = bytearray()
    async for chunk in request.stream():
        buf.extend(chunk)
        if len(buf) > limit:
            raise HTTPException(status_code=413, detail="Rekaman terlalu besar")
    return bytes(buf)


def _run_transcription(db_dep, response_id: str, question_id: str, key: str) -> None:
    gen = db_dep()
    db = next(gen)
    try:
        service.transcribe_answer_audio(db, response_id, question_id, key)
    finally:
        gen.close()
