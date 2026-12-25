import base64
import json
import logging
import math
from datetime import UTC, date, datetime, timedelta, timezone
from uuid import UUID

from fastapi import HTTPException, UploadFile
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core import storage
from app.core.database import assert_not_referenced, parse_uuid
from app.core.llm import ai_configured, chat_completion, embed_texts, vision_completion
from app.core.pagination import paginate, search_filter
from app.core.sequences import next_code
from app.modules import audit
from app.modules.auth.service import ensure_tenant_user
from app.modules.blacklist import matching as blacklist_matching
from app.modules.clients.models import Client
from app.modules.recruitment.models import (
    Candidate,
    CandidateExperience,
    CandidateStatus,
    HrDocumentSettings,
    InterviewSchedule,
    JobOrder,
    JobOrderBusinessStatus,
    JobOrderStatus,
    JobOrderTemplate,
    Placement,
    PlacementStatus,
    ReferralProgramSetting,
    ReferralReward,
    ReferralRewardStatus,
)
from app.modules.recruitment.schemas import (
    CandidateCreate,
    CandidateExperienceCreate,
    CandidateUpdate,
    InterviewScheduleCreate,
    InterviewScheduleUpdate,
    JobOrderCreate,
    JobOrderTemplateCreate,
    JobOrderTemplateUpdate,
    JobOrderUpdate,
    OfferingSendIn,
    PlacementCreate,
)
from app.modules.talentpool.models import CvIntake

logger = logging.getLogger(__name__)

# ---------- Job orders ----------


def _get_job_order(db: Session, jo_id: str) -> JobOrder:
    jo = db.get(JobOrder, parse_uuid(jo_id))
    if jo is None:
        raise HTTPException(status_code=404, detail="Job order tidak ditemukan")
    return jo


def _generate_request_id(db: Session) -> str:
    """JO/{tahun}/{urutan berjalan} — ikut pola EMP-0001/INV/{tahun}/0001 yang sudah ada.

    MAX-based (bukan COUNT) supaya tidak tabrakan kalau ada JO tahun ini
    yang sudah dihapus (COUNT turun, tapi nomor tertinggi yang pernah
    dipakai tidak). Race antar-request bersamaan tetap mungkin tanpa lock
    -- ditangkap `UniqueConstraint("tenant_id", "request_id")` + retry di
    `create_job_order` (temuan audit 2026-09-02, sebelumnya tidak ada
    constraint sama sekali sehingga tabrakan sukses diam-diam)."""
    year = date.today().year
    prefix = f"JO/{year}/"
    existing = db.scalars(
        select(JobOrder.request_id).where(JobOrder.request_id.like(f"{prefix}%"))
    ).all()
    max_seq = 0
    for req_id in existing:
        if req_id is None:
            continue
        try:
            max_seq = max(max_seq, int(req_id.rsplit("/", 1)[-1]))
        except ValueError:
            continue
    return f"{prefix}{max_seq + 1:04d}"


def create_job_order(db: Session, payload: JobOrderCreate) -> JobOrder:
    if db.get(Client, parse_uuid(payload.client_id)) is None:
        raise HTTPException(status_code=404, detail="Klien tidak ditemukan")
    data = payload.model_dump()
    auto_request_id = not data.get("request_id")
    if not data.get("request_date"):
        data["request_date"] = date.today()
    # `screening_questions`/`benefits`/`working_days` itu properti read-only
    # (turunan JSON) di model — simpan ke kolom mentahnya, bukan lewat nama
    # atribut yang sama.
    questions = data.pop("screening_questions", None)
    data["screening_questions_json"] = json.dumps(questions) if questions else None
    benefits = data.pop("benefits", None)
    data["benefits_json"] = json.dumps(benefits) if benefits else None
    working_days = data.pop("working_days", None)
    data["working_days_json"] = json.dumps(working_days) if working_days else None

    # Retry kalau request_id auto-generate tabrakan (race antar-request
    # bersamaan, MAX-based tanpa lock tetap bisa collide) -- request_id
    # manual dari user TIDAK di-retry, tabrakan di situ harus jelas ke user
    # (klien kirim ID yang sama dua kali = memang salah, bukan di-generate
    # ulang diam-diam).
    max_attempts = 5 if auto_request_id else 1
    for attempt in range(max_attempts):
        if auto_request_id:
            data["request_id"] = _generate_request_id(db)
        jo = JobOrder(**data)
        db.add(jo)
        try:
            db.commit()
            break
        except IntegrityError:
            db.rollback()
            if attempt == max_attempts - 1:
                raise HTTPException(
                    status_code=409, detail="Request ID job order sudah dipakai"
                ) from None
    db.refresh(jo)
    # Fase 11: channel otomatis per job order (#jo-…)
    try:
        from app.modules.chat.service import ensure_job_order_channel

        ensure_job_order_channel(db, jo)
    except Exception:
        pass
    return jo


def list_job_orders(
    db: Session,
    client_id: str | None = None,
    status: JobOrderStatus | None = None,
    limit: int = 200,
    offset: int = 0,
) -> tuple[list[JobOrder], int]:
    """`limit` default 200 -- sebelumnya TANPA batas sama sekali (temuan
    audit performa 2026-09-02: endpoint list mengembalikan seluruh tabel).
    200 dipilih supaya tidak memutus alur yang sudah ada sekarang (data
    dev/demo jauh di bawah itu) sambil tetap membatasi query kalau tabel
    membesar -- bukan solusi pagination penuh (itu pekerjaan UI terpisah),
    cuma jaring pengaman di query."""
    stmt = select(JobOrder).order_by(JobOrder.created_at.desc())
    if client_id:
        stmt = stmt.where(JobOrder.client_id == parse_uuid(client_id))
    if status is not None:
        stmt = stmt.where(JobOrder.status == status)
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = list(db.execute(stmt.limit(limit).offset(offset)).scalars())
    return rows, total


def list_stale_job_orders(db: Session) -> list[JobOrder]:
    """JO business_status=dibuka dan request_date >= 30 hari lalu (PRD v3.1 Patch 3)."""
    stmt = (
        select(JobOrder)
        .where(JobOrder.business_status == JobOrderBusinessStatus.open)
        .order_by(JobOrder.request_date)
    )
    return [jo for jo in db.execute(stmt).scalars() if jo.is_stale]


def get_job_order(db: Session, jo_id: str) -> JobOrder:
    return _get_job_order(db, jo_id)


def update_job_order(db: Session, jo_id: str, payload: JobOrderUpdate) -> JobOrder:
    jo = _get_job_order(db, jo_id)
    data = payload.model_dump(exclude_unset=True)
    if "screening_questions" in data:
        questions = data.pop("screening_questions")
        jo.screening_questions_json = json.dumps(questions) if questions else None
    if "benefits" in data:
        benefits = data.pop("benefits")
        jo.benefits_json = json.dumps(benefits) if benefits else None
    if "working_days" in data:
        working_days = data.pop("working_days")
        jo.working_days_json = json.dumps(working_days) if working_days else None
    for field, value in data.items():
        setattr(jo, field, value)
    # Update parsial: cek rentang gabungan nilai lama + baru.
    if jo.salary_min is not None and jo.salary_max is not None and jo.salary_min > jo.salary_max:
        db.rollback()
        raise HTTPException(status_code=422, detail="Gaji min tidak boleh melebihi gaji max")
    db.commit()
    db.refresh(jo)
    return jo


def delete_job_order(db: Session, jo_id: str) -> None:
    jo = _get_job_order(db, jo_id)
    assert_not_referenced(db, "job_orders", jo.id, "Job order")
    db.delete(jo)
    db.commit()


def job_order_document_download_url(db: Session, jo_id: str) -> str:
    jo = _get_job_order(db, jo_id)
    if not jo.source_document_object_key:
        raise HTTPException(status_code=404, detail="Job order ini tidak punya dokumen sumber")
    audit.log_event(
        db,
        action="job_order_document.download_url",
        entity_type="job_order",
        entity_id=jo.id,
        detail={"file_name": jo.source_document_file_name},
    )
    return storage.presigned_get_url(jo.source_document_object_key)


# ---------- Template & generate dokumen Job Order (Fase 21 item 4) ----------


def _get_job_order_template(db: Session, template_id: str) -> JobOrderTemplate:
    tmpl = db.get(JobOrderTemplate, parse_uuid(template_id))
    if tmpl is None:
        raise HTTPException(status_code=404, detail="Template Job Order tidak ditemukan")
    return tmpl


def create_job_order_template(db: Session, payload: JobOrderTemplateCreate) -> JobOrderTemplate:
    tmpl = JobOrderTemplate(**payload.model_dump())
    db.add(tmpl)
    db.commit()
    db.refresh(tmpl)
    return tmpl


def list_job_order_templates(db: Session, active_only: bool = False) -> list[JobOrderTemplate]:
    stmt = select(JobOrderTemplate).order_by(JobOrderTemplate.created_at.desc())
    if active_only:
        stmt = stmt.where(JobOrderTemplate.is_active.is_(True))
    return list(db.execute(stmt).scalars())


def get_job_order_template(db: Session, template_id: str) -> JobOrderTemplate:
    return _get_job_order_template(db, template_id)


def update_job_order_template(
    db: Session, template_id: str, payload: JobOrderTemplateUpdate
) -> JobOrderTemplate:
    tmpl = _get_job_order_template(db, template_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(tmpl, field, value)
    db.commit()
    db.refresh(tmpl)
    return tmpl


def generate_job_order_document(db: Session, jo_id: str, template_id: str) -> JobOrder:
    """Fase 21 item 4 — generate dokumen JO dari template, reuse penuh
    infrastruktur rendering PDF Fase 20 (`presales.rendering`). Isi dokumen
    100% dari field JobOrder sendiri (lihat catatan di `JobOrderTemplate`) --
    tidak ada field_values terpisah seperti Quotation/Agreement."""
    from app.modules.presales.rendering import render_document_pdf, store_generated_document

    jo = _get_job_order(db, jo_id)
    template = _get_job_order_template(db, template_id)
    client = db.get(Client, jo.client_id)

    salary_range = None
    if jo.salary_min or jo.salary_max:
        salary_range = f"Rp{jo.salary_min or 0:,.0f} – Rp{jo.salary_max or 0:,.0f}"
    working_hours = None
    if jo.working_hours_start and jo.working_hours_end:
        working_hours = (
            f"{jo.working_hours_start.strftime('%H:%M')} – {jo.working_hours_end.strftime('%H:%M')}"
        )

    sections = [
        ("Posisi", jo.title),
        ("Klien", client.name if client else "-"),
        ("Area", jo.area or "-"),
        ("Jumlah Kebutuhan", f"{jo.headcount} orang"),
        ("Range Gaji", salary_range or "-"),
        (
            "Durasi Kontrak",
            f"{jo.contract_duration_months} bulan" if jo.contract_duration_months else "-",
        ),
        ("Jam Kerja", working_hours or "-"),
        ("Hari Kerja", ", ".join(jo.working_days) if jo.working_days else "-"),
        ("Benefit", ", ".join(jo.benefits) if jo.benefits else "-"),
        ("Kualifikasi", jo.requirements or "-"),
        ("Deskripsi", jo.description or "-"),
    ]

    pdf_bytes = render_document_pdf(
        title="Dokumen Job Order",
        subtitle=f"{jo.request_id or jo.id}",
        sections=sections,
        footer_text=template.footer_text,
        accent_color=template.accent_color,
    )
    object_key = store_generated_document(
        object_prefix=f"job-orders/{jo.id}",
        file_name=f"jo-{jo.id}.pdf",
        data=pdf_bytes,
    )
    jo.generated_document_object_key = object_key
    jo.generated_document_at = datetime.now(UTC)
    db.commit()
    db.refresh(jo)
    audit.log_event(
        db,
        action="job_order_document.generated",
        entity_type="job_order",
        entity_id=jo.id,
        object_key=object_key,
    )
    return jo


def job_order_generated_document_download_url(db: Session, jo_id: str) -> str:
    jo = _get_job_order(db, jo_id)
    if not jo.generated_document_object_key:
        raise HTTPException(
            status_code=404, detail="Job order ini belum punya dokumen ter-generate"
        )
    audit.log_event(
        db,
        action="job_order_generated_document.download_url",
        entity_type="job_order",
        entity_id=jo.id,
        object_key=jo.generated_document_object_key,
    )
    return storage.presigned_get_url(jo.generated_document_object_key)


# ---------- Ekstraksi dokumen Job Order / Manpower Requisition (PRD v3.1 Patch 3b) ----------

_JO_ALLOWED_MIME = (
    "application/pdf",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
    "image/png",
    "image/jpeg",
    "image/webp",
)
_JO_MAX_BYTES = 10 * 1024 * 1024

_JO_EXTRACTION_PROMPT = (
    "Anda mesin ekstraksi dokumen Job Order / Manpower Requisition dari perusahaan "
    "outsourcing Indonesia. Baca dokumen dan kembalikan HANYA JSON sesuai skema tetap "
    "berikut:\n"
    "{\n"
    '  "requisition_code": string|null,\n'
    '  "job_title": string|null,\n'
    '  "client_name": string|null,\n'
    '  "area_location": string|null,\n'
    '  "headcount": number|null,\n'
    '  "request_effective_date": "YYYY-MM-DD"|null,\n'
    '  "contract_start_date": "YYYY-MM-DD"|null,\n'
    '  "contract_end_date": "YYYY-MM-DD"|null,\n'
    '  "gross_basic_salary": number|null,\n'
    '  "mandatory_criteria": [string],\n'
    '  "preferred_criteria": [string],\n'
    '  "job_description_summary": string|null\n'
    "}\n"
    "Gunakan null/[] untuk data yang tidak ada. Jangan mengarang angka atau tanggal. "
    "gross_basic_salary hanya angka gaji pokok bulanan (bukan total dengan tunjangan)."
)


def _jo_doc_kind(data: bytes, file_name: str, mime_type: str) -> str:
    """Reuse deteksi jenis dokumen dari talentpool — bukan duplikasi logic."""
    from app.modules.talentpool.models import CvDocKind
    from app.modules.talentpool.service import detect_doc_kind

    kind = detect_doc_kind(data, file_name, mime_type)
    return kind.value if isinstance(kind, CvDocKind) else str(kind)


async def extract_job_order_document(db: Session, file: UploadFile) -> dict:
    """Upload dokumen JO -> ekstraksi AI one-shot -> saran field (BELUM buat JobOrder).

    Beda dari CV Intake: dokumen ini bukan sumber yang butuh alur review
    berjenjang — user me-review langsung di form create JO, jadi cukup
    ekstraksi sekali pakai. Dokumen tetap disimpan (utk viewer di kolom
    Request ID) via object_key yang dikembalikan.
    """
    mime = (file.content_type or "").lower()
    if mime not in _JO_ALLOWED_MIME:
        raise HTTPException(status_code=422, detail="Format dokumen harus PDF, DOCX, atau gambar")
    data = await file.read()
    if len(data) > _JO_MAX_BYTES:
        raise HTTPException(status_code=422, detail="Ukuran dokumen maksimal 10 MB")

    kind = _jo_doc_kind(data, file.filename or "job-order.pdf", mime)
    if kind in ("pdf_scan", "image"):
        img_mime = "image/png" if kind == "image" else "application/pdf"
        raw = vision_completion(
            _JO_EXTRACTION_PROMPT,
            "Ekstrak data Job Order dari dokumen hasil scan ini.",
            image_b64=base64.b64encode(data).decode(),
            mime_type=img_mime,
            feature="recruitment.jo_intake",
        )
    else:
        from app.modules.talentpool.service import _docx_text, _pdf_text

        text = _docx_text(data) if kind == "docx" else _pdf_text(data)
        raw = chat_completion(
            _JO_EXTRACTION_PROMPT,
            f"DOKUMEN JOB ORDER:\n{text[:24000]}",
            feature="recruitment.jo_intake",
        )
    parsed = raw if isinstance(raw, dict) else {}

    contract_start = _safe_date_str(parsed.get("contract_start_date"))
    contract_end = _safe_date_str(parsed.get("contract_end_date"))
    duration_months = None
    if contract_start and contract_end:
        start_d, end_d = date.fromisoformat(contract_start), date.fromisoformat(contract_end)
        if end_d > start_d:
            duration_months = round((end_d - start_d).days / 30.44) or 1

    object_key = storage.new_object_key("job-order-docs", file.filename or "job-order.pdf")
    storage.put_object(object_key, data, mime)

    return {
        "object_key": object_key,
        "file_name": (file.filename or "job-order.pdf")[:255],
        "requisition_code": str(parsed.get("requisition_code") or "").strip()[:50] or None,
        "job_title": str(parsed.get("job_title") or "").strip()[:255] or None,
        "client_name": str(parsed.get("client_name") or "").strip()[:255] or None,
        "area_location": str(parsed.get("area_location") or "").strip()[:120] or None,
        "headcount": _safe_int(parsed.get("headcount")),
        "request_effective_date": _safe_date_str(parsed.get("request_effective_date")),
        "contract_start_date": contract_start,
        "contract_end_date": contract_end,
        "contract_duration_months": duration_months,
        "gross_basic_salary": _safe_float(parsed.get("gross_basic_salary")),
        "mandatory_criteria": _clean_str_list(parsed.get("mandatory_criteria")),
        "preferred_criteria": _clean_str_list(parsed.get("preferred_criteria")),
        "job_description_summary": str(parsed.get("job_description_summary") or "").strip()[:2000]
        or None,
    }


def _clean_str_list(value) -> list[str]:
    if not isinstance(value, list):
        return []
    return [str(c).strip()[:300] for c in value if str(c).strip()]


def _safe_date_str(value) -> str | None:
    try:
        return date.fromisoformat(str(value).strip()).isoformat()
    except (TypeError, ValueError):
        return None


def _safe_int(value) -> int | None:
    try:
        return int(value) if value is not None else None
    except (TypeError, ValueError):
        return None


def _safe_float(value) -> float | None:
    try:
        return round(float(value), 2) if value is not None else None
    except (TypeError, ValueError):
        return None


# ---------- Candidates ----------


def _get_candidate(db: Session, candidate_id: str) -> Candidate:
    candidate = db.get(Candidate, parse_uuid(candidate_id))
    if candidate is None:
        raise HTTPException(status_code=404, detail="Kandidat tidak ditemukan")
    return candidate


def _generate_candidate_reference(db: Session) -> str:
    return next_code(db, Candidate.reference, "CAND-", 5)


def _pop_candidate_json_lists(data: dict) -> dict:
    """`skills_list`/`languages` itu properti read-only (turunan JSON) di
    model -- simpan ke kolom `*_json` mentahnya, pola sama seperti
    `benefits`/`working_days` milik JobOrder."""
    if "skills_list" in data:
        skills = data.pop("skills_list")
        data["skills_json"] = json.dumps(skills) if skills else None
    if "languages" in data:
        languages = data.pop("languages")
        data["languages_json"] = json.dumps(languages) if languages else None
    return data


def create_candidate(db: Session, payload: CandidateCreate) -> Candidate:
    data = _pop_candidate_json_lists(payload.model_dump())
    data["reference"] = _generate_candidate_reference(db)
    referral_code = data.pop("referral_code", None)
    if referral_code:
        from app.modules.hrd.service import get_employee_by_referral_code

        referrer = get_employee_by_referral_code(db, referral_code)
        data["referred_by_employee_id"] = referrer.id if referrer else None
    candidate = Candidate(**data)
    db.add(candidate)
    db.commit()
    db.refresh(candidate)
    return candidate


async def upload_cv(db: Session, candidate_id: str, file: UploadFile) -> Candidate:
    candidate = _get_candidate(db, candidate_id)
    data = await file.read()
    if not data:
        raise HTTPException(status_code=422, detail="File CV kosong")
    if len(data) > 25 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Ukuran CV maksimal 25 MB")
    file_name = file.filename or "cv.pdf"
    previous_key = candidate.cv_object_key
    candidate.cv_object_key = storage.new_object_key(f"candidates/{candidate.id}", file_name)
    content_type = file.content_type or "application/octet-stream"
    storage.put_object(candidate.cv_object_key, data, content_type)
    candidate.cv_file_name = file_name[:255]
    db.commit()
    # Berkas lama tidak dirujuk lagi -> hapus, supaya hak hapus UU PDP tuntas.
    if previous_key:
        storage.delete_object(previous_key)
    db.refresh(candidate)
    audit.log_event(
        db,
        action="cv.upload",
        entity_type="candidate",
        entity_id=candidate.id,
        object_key=candidate.cv_object_key,
        detail={"file_name": file_name},
    )
    return candidate


def list_candidates(
    db: Session,
    status: CandidateStatus | None = None,
    q: str | None = None,
    limit: int = 200,
    offset: int = 0,
) -> tuple[list[Candidate], int]:
    """`limit` default 200 -- temuan audit performa 2026-09-02: sebelumnya
    tanpa batas, dan tabel ini yang paling berisiko (teardown MyOHRIS
    menunjukkan skala nyata 95 ribu kandidat). Gunakan `q` (search) untuk
    UI seperti dropdown pemilihan kandidat, bukan andalkan limit tinggi."""
    stmt = select(Candidate).order_by(Candidate.created_at.desc())
    if status is not None:
        stmt = stmt.where(Candidate.status == status)
    if q:
        stmt = stmt.where(Candidate.full_name.ilike(f"%{q}%"))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = list(db.execute(stmt.limit(limit).offset(offset)).scalars())
    return rows, total


def get_candidate(db: Session, candidate_id: str) -> Candidate:
    return _get_candidate(db, candidate_id)


def update_candidate(db: Session, candidate_id: str, payload: CandidateUpdate) -> Candidate:
    candidate = _get_candidate(db, candidate_id)
    data = _pop_candidate_json_lists(payload.model_dump(exclude_unset=True))
    previous_status = candidate.status
    for field, value in data.items():
        setattr(candidate, field, value)
    db.commit()
    db.refresh(candidate)
    if "status" in data and candidate.status != previous_status:
        audit.log_event(
            db,
            action="candidate.status_changed",
            entity_type="candidate",
            entity_id=candidate.id,
            detail={"from": previous_status.value, "to": candidate.status.value},
        )
    return candidate


def candidate_activity_log(db: Session, candidate_id: str, limit: int = 100):
    """Fase 24 -- Log Book kandidat, reuse `audit.query_logs` per-entity yang
    sudah generic, bukan tabel baru."""
    candidate = _get_candidate(db, candidate_id)
    rows, _total = audit.query_logs(
        db, entity_type="candidate", entity_id=candidate.id, limit=limit
    )
    return [audit.to_out(row) for row in rows]


# ---------- Riwayat pengalaman kandidat (Fase 24) ----------


def create_candidate_experience(
    db: Session, candidate_id: str, payload: CandidateExperienceCreate
) -> CandidateExperience:
    candidate = _get_candidate(db, candidate_id)
    experience = CandidateExperience(candidate_id=candidate.id, **payload.model_dump())
    db.add(experience)
    db.commit()
    db.refresh(experience)
    return experience


def list_candidate_experiences(db: Session, candidate_id: str) -> list[CandidateExperience]:
    candidate = _get_candidate(db, candidate_id)
    return list(candidate.experiences)


def delete_candidate_experience(db: Session, experience_id: str) -> None:
    experience = db.get(CandidateExperience, parse_uuid(experience_id))
    if experience is None:
        raise HTTPException(status_code=404, detail="Riwayat pengalaman tidak ditemukan")
    db.delete(experience)
    db.commit()


def delete_candidate(db: Session, candidate_id: str) -> None:
    candidate = _get_candidate(db, candidate_id)
    assert_not_referenced(db, "candidates", candidate.id, "Kandidat")
    db.delete(candidate)
    db.commit()


def cv_download_url(db: Session, candidate_id: str) -> str:
    candidate = _get_candidate(db, candidate_id)
    if not candidate.cv_object_key:
        raise HTTPException(status_code=404, detail="Kandidat belum punya CV")
    audit.log_event(
        db,
        action="cv.download_url",
        entity_type="candidate",
        entity_id=candidate.id,
        object_key=candidate.cv_object_key,
        detail={"file_name": candidate.cv_file_name},
    )
    return storage.presigned_get_url(candidate.cv_object_key)


# ---------- Placements ----------


def create_placement(db: Session, payload: PlacementCreate) -> Placement:
    candidate = _get_candidate(db, str(payload.candidate_id))
    jo = _get_job_order(db, str(payload.job_order_id))
    # Fase 29 lanjutan: blacklist approved = blocking check sebelum masuk
    # pipeline (dicek sebelum duplikat supaya pesannya jelas untuk recruiter).
    if blacklist_matching.is_blacklisted(db, candidate):
        raise HTTPException(status_code=422, detail=blacklist_matching.BLACKLIST_BLOCK_DETAIL)
    duplicate = db.execute(
        select(Placement).where(
            Placement.candidate_id == candidate.id,
            Placement.job_order_id == jo.id,
        )
    ).scalar_one_or_none()
    if duplicate is not None:
        raise HTTPException(status_code=409, detail="Kandidat sudah diusulkan ke job order ini")
    placement = Placement(**payload.model_dump())
    db.add(placement)
    # PRD v3.1 Patch 2: Placement sekarang dibuat sejak sourcing (status default
    # `sourced`), bukan lagi saat siap ditawari — kandidat baru masuk tahap
    # screening, belum interview.
    candidate.status = CandidateStatus.screening
    if jo.status == JobOrderStatus.open:
        jo.status = JobOrderStatus.screening
    db.commit()
    db.refresh(placement)
    # PRD v3.0 auto prospek→aktif: placement pertama untuk client ini → client aktif
    try:
        from datetime import datetime

        from app.modules.clients.models import ClientStatus

        client = db.get(Client, jo.client_id)
        if client and client.status != ClientStatus.active:
            existing_active = (
                db.execute(
                    select(Placement)
                    .join(JobOrder, Placement.job_order_id == JobOrder.id)
                    .where(
                        JobOrder.client_id == client.id,
                        Placement.status != PlacementStatus.cancelled,
                    )
                )
                .scalars()
                .first()
            )
            if existing_active and existing_active.id == placement.id:
                client.status = ClientStatus.active
                try:
                    client.activated_at = datetime.now(UTC)
                except Exception:
                    pass
                audit.log_event(
                    db,
                    action="client.auto_activated",
                    entity_type="client",
                    entity_id=str(client.id),
                    detail={"placement_id": str(placement.id)},
                )
                db.commit()
    except Exception:
        pass
    # Fase 13: kunci versi CV standar terbaru sebagai bukti submission (§10.3).
    try:
        from app.modules.talentpool.service import lock_version_for_placement

        lock_version_for_placement(db, candidate_id=candidate.id, placement_id=placement.id)
    except Exception:
        pass
    # Fase 11: channel proyek otomatis + invite outsourcing
    try:
        from app.modules.chat.service import ensure_project_channel

        ensure_project_channel(db, placement)
    except Exception:
        pass
    # Fase 27: reward referral kalau kandidat direferensikan & program aktif
    try:
        _create_referral_reward_if_applicable(db, placement, candidate)
    except Exception:
        pass
    return placement


def list_placements(
    db: Session,
    job_order_id: str | None = None,
    status: PlacementStatus | None = None,
    candidate_id: str | None = None,
) -> list[Placement]:
    return list(db.execute(_placements_stmt(job_order_id, status, candidate_id)).scalars())


def list_placements_page(
    db: Session,
    job_order_id: str | None = None,
    status: PlacementStatus | None = None,
    candidate_id: str | None = None,
    q: str | None = None,
    *,
    limit: int,
    offset: int = 0,
) -> tuple[list[Placement], int]:
    return paginate(db, _placements_stmt(job_order_id, status, candidate_id, q), limit, offset)


def _placements_stmt(
    job_order_id: str | None,
    status: PlacementStatus | None,
    candidate_id: str | None,
    q: str | None = None,
):
    stmt = select(Placement).order_by(Placement.created_at.desc())
    if job_order_id:
        stmt = stmt.where(Placement.job_order_id == parse_uuid(job_order_id))
    if status is not None:
        stmt = stmt.where(Placement.status == status)
    if candidate_id:
        stmt = stmt.where(Placement.candidate_id == parse_uuid(candidate_id))
    cond = search_filter(q, Candidate.full_name, JobOrder.title)
    if cond is not None:
        stmt = (
            stmt.join(Candidate, Placement.candidate_id == Candidate.id)
            .join(JobOrder, Placement.job_order_id == JobOrder.id)
            .where(cond)
        )
    return stmt


def _has_live_placement(db: Session, candidate_id: UUID, *, exclude: UUID) -> bool:
    return (
        db.execute(
            select(Placement.id)
            .where(
                Placement.candidate_id == candidate_id,
                Placement.id != exclude,
                Placement.status.not_in((PlacementStatus.rejected, PlacementStatus.cancelled)),
            )
            .limit(1)
        ).first()
        is not None
    )


def _reopen_if_unfilled(db: Session, jo: JobOrder) -> None:
    """Kebalikan dari penandaan `filled`: karyawan yang batal bergabung membuka
    lagi kuota job order-nya."""
    db.flush()
    onboarded = db.scalar(
        select(func.count(Placement.id)).where(
            Placement.job_order_id == jo.id, Placement.status == PlacementStatus.onboarded
        )
    )
    if jo.status == JobOrderStatus.filled and (onboarded or 0) < jo.headcount:
        jo.status = JobOrderStatus.screening


def update_placement_status(
    db: Session,
    placement_id: str,
    new_status: PlacementStatus,
    ojt_start_date: date | None = None,
    ojt_end_date: date | None = None,
    note: str | None = None,
) -> Placement:
    placement = db.get(Placement, parse_uuid(placement_id))
    if placement is None:
        raise HTTPException(status_code=404, detail="Placement tidak ditemukan")
    # Fase 29 lanjutan: kandidat ter-blacklist hanya boleh dikeluarkan dari
    # pipeline (gagal/batal). Menutup reaktivasi placement lama ke Sourcing
    # dan kemajuan placement yang sudah berjalan / masuk lewat job portal.
    if new_status not in (PlacementStatus.rejected, PlacementStatus.cancelled):
        blocked = db.get(Candidate, placement.candidate_id)
        if blocked is not None and blacklist_matching.is_blacklisted(db, blocked):
            raise HTTPException(status_code=422, detail=blacklist_matching.BLACKLIST_BLOCK_DETAIL)
    previous_status = placement.status
    placement.status = new_status
    if ojt_start_date is not None:
        placement.ojt_start_date = ojt_start_date
    if ojt_end_date is not None:
        placement.ojt_end_date = ojt_end_date
    # Alasan gagal/batal dicatat di titik transisi -- direset kalau kandidat
    # ditarik keluar dari status terminal (mis. didaftarkan ulang), supaya
    # tidak ada alasan basi nempel di placement yang sudah lanjut lagi.
    if new_status in (PlacementStatus.rejected, PlacementStatus.cancelled):
        placement.rejection_note = note
    else:
        placement.rejection_note = None
    candidate = db.get(Candidate, placement.candidate_id)
    jo = db.get(JobOrder, placement.job_order_id)
    previous_candidate_status = candidate.status if candidate else None
    if candidate and jo:
        if new_status in (
            PlacementStatus.interview_internal,
            PlacementStatus.interview_client,
        ):
            candidate.status = CandidateStatus.interview
        elif new_status == PlacementStatus.offering:
            candidate.status = CandidateStatus.offered
        elif new_status == PlacementStatus.onboarded:
            candidate.status = CandidateStatus.placed
            # Session tanpa autoflush: tanpa ini placement yang baru bergabung
            # belum ikut terhitung dan job order tidak pernah jadi `filled`.
            db.flush()
            active = db.execute(
                select(Placement).where(
                    Placement.job_order_id == jo.id,
                    Placement.status == PlacementStatus.onboarded,
                )
            ).scalars()
            if len(list(active)) >= jo.headcount:
                jo.status = JobOrderStatus.filled
        elif new_status in (
            PlacementStatus.cancelled,
            PlacementStatus.rejected,
        ) and candidate.status in (
            CandidateStatus.screening,
            CandidateStatus.interview,
            CandidateStatus.offered,
        ):
            # Satu kandidat bisa diproses di beberapa JO: baru "gagal" bila
            # tidak ada placement lain yang masih berjalan.
            if not _has_live_placement(db, candidate.id, exclude=placement.id):
                candidate.status = CandidateStatus.rejected
        elif new_status in (
            PlacementStatus.sourced,
            PlacementStatus.screening,
        ) and candidate.status in (CandidateStatus.rejected, CandidateStatus.new):
            candidate.status = CandidateStatus.screening
        if previous_status == PlacementStatus.onboarded and new_status != previous_status:
            _reopen_if_unfilled(db, jo)
    db.commit()
    db.refresh(placement)
    if (
        candidate is not None
        and previous_candidate_status is not None
        and candidate.status != previous_candidate_status
    ):
        audit.log_event(
            db,
            action="candidate.status_changed",
            entity_type="candidate",
            entity_id=candidate.id,
            detail={
                "from": previous_candidate_status.value,
                "to": candidate.status.value,
                "via_placement_status": new_status.value,
            },
        )
    return placement


def _get_placement(db: Session, placement_id: str) -> Placement:
    placement = db.get(Placement, parse_uuid(placement_id))
    if placement is None:
        raise HTTPException(status_code=404, detail="Placement tidak ditemukan")
    return placement


def _offering_letter_pdf(
    db: Session,
    placement: Placement,
    candidate: Candidate,
    jo: JobOrder,
    client: Client,
    offered_salary: float,
) -> bytes:
    """PDF surat penawaran kerja dibrandingi tenant — PRD v3.0 §4 aksi "Offering"."""
    from io import BytesIO

    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.lib.units import mm
    from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table

    from app.modules.platform.models import Tenant

    tenant = db.get(Tenant, placement.tenant_id)
    tenant_name = tenant.name if tenant else "-"

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=22 * mm,
        rightMargin=22 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        title=f"Surat Penawaran Kerja - {candidate.full_name}",
    )
    styles = getSampleStyleSheet()
    normal = styles["Normal"]
    normal.fontSize = 10
    normal.leading = 15

    today = date.today().strftime("%d %B %Y")
    start = (
        placement.start_date.strftime("%d %B %Y") if placement.start_date else "menyusul konfirmasi"
    )

    # Nama kandidat/klien/JO masuk markup reportlab: wajib di-escape, kalau
    # tidak nama berisi `<` atau `&` membuat PDF gagal dibuat.
    from xml.sax.saxutils import escape as _x

    story = [
        Paragraph(f"<b>{_x(tenant_name)}</b>", styles["Heading2"]),
        Spacer(1, 4),
        Paragraph(f"{today}", normal),
        Spacer(1, 14),
        Paragraph("<b>SURAT PENAWARAN KERJA</b>", styles["Heading3"]),
        Spacer(1, 10),
        Paragraph(f"Kepada Yth. <b>{_x(candidate.full_name)}</b>", normal),
        Spacer(1, 10),
        Paragraph(
            f"Dengan hormat, sehubungan dengan proses rekrutmen untuk posisi "
            f"<b>{_x(jo.title)}</b> pada klien <b>{_x(client.name)}</b>, dengan ini kami "
            f"sampaikan penawaran bekerja dengan rincian sebagai berikut:",
            normal,
        ),
        Spacer(1, 8),
        Table(
            [
                ["Posisi", ": " + jo.title],
                ["Penempatan (Klien)", ": " + client.name],
                ["Gaji Ditawarkan", f": Rp {offered_salary:,.0f} / bulan"],
                ["Perkiraan Tanggal Mulai", ": " + start],
            ],
            colWidths=[50 * mm, 105 * mm],
        ),
        Spacer(1, 14),
        Paragraph(
            "Mohon konfirmasi kesediaan Anda dengan menandatangani surat ini secara "
            "elektronik. Rincian lengkap syarat &amp; ketentuan kerja akan dituangkan "
            "dalam kontrak kerja setelah penawaran ini diterima.",
            normal,
        ),
        Spacer(1, 20),
        Paragraph(f"Hormat kami,<br/>{_x(tenant_name)}", normal),
    ]
    doc.build(story)
    return buf.getvalue()


def get_hr_document_settings(db: Session) -> HrDocumentSettings:
    """Get-or-create, pola sama `talentpool.service.get_branding` -- satu
    baris per tenant, dibuat on-demand kalau belum ada. Dipakai surat
    penawaran (di sini) DAN email kontrak kerja (`hrd.service.
    send_contract_for_signature`) -- satu alamat kembali utk semua dokumen
    HR yang perlu ditandatangani lalu dikirim balik."""
    settings = db.execute(select(HrDocumentSettings)).scalars().first()
    if settings is None:
        settings = HrDocumentSettings()
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


def require_return_emails(db: Session) -> str:
    """Alamat pengembalian dokumen HR; 422 bila tenant belum mengisinya."""
    # Dibaca langsung (bukan get-or-create): pembuatan barisnya melakukan commit
    # dan akan ikut menyimpan perubahan pemanggil yang lalu ditolak di sini.
    return_emails = (db.execute(select(HrDocumentSettings.return_emails)).scalar() or "").strip()
    if not return_emails:
        raise HTTPException(
            status_code=422,
            detail=(
                "Email pengembalian dokumen HR belum diisi. Minta admin/management "
                "mengisinya di halaman Job Order, menu Pengaturan Email Dokumen HR"
            ),
        )
    return return_emails


def update_hr_document_settings(db: Session, return_emails: str) -> HrDocumentSettings:
    settings = get_hr_document_settings(db)
    settings.return_emails = return_emails.strip()[:500]
    db.commit()
    db.refresh(settings)
    return settings


def send_offering_letter(db: Session, placement_id: str, payload: OfferingSendIn):
    """PRD v3.0 §4 aksi 2/3 "Offering": surat penawaran PDF -> status offered -> esign.

    Gap 2026-09-07 (temuan lewat perbandingan alur MYOHRIS): sebelumnya
    TIDAK ADA email sungguhan yang dikirim ke kandidat sama sekali --
    sandbox esign cuma simulasi lokal, Privy cuma upload dokumen ke
    provider tanpa email kita sendiri. Kandidat tidak pernah diberi tahu
    ada penawaran kalau bukan dari notifikasi generik milik provider TTE.
    Sekarang email dikirim eksplisit lewat SMTP kita sendiri, sama pola
    "fail loudly" dengan `send_quotation_email`/`send_payslip_email`.
    """
    from app.core.config import get_settings as get_app_settings
    from app.modules.esign.service import send_placement_offering
    from app.modules.notifications.service import send_raw_email_with_attachment
    from app.modules.platform.models import Tenant

    placement = _get_placement(db, placement_id)
    if placement.status in (
        PlacementStatus.onboarded,
        PlacementStatus.rejected,
        PlacementStatus.cancelled,
    ):
        # Penawaran memindahkan placement ke `hired`: karyawan yang sudah
        # bergabung mundur, yang sudah gagal/batal hidup lagi.
        raise HTTPException(
            status_code=409,
            detail="Placement sudah selesai (bergabung/gagal/batal), tidak bisa dikirimi penawaran",
        )
    candidate = _get_candidate(db, str(placement.candidate_id))
    jo = _get_job_order(db, str(placement.job_order_id))
    client = db.get(Client, jo.client_id)
    if client is None:
        raise HTTPException(status_code=404, detail="Klien job order tidak ditemukan")

    if payload.offered_salary is not None:
        placement.offered_salary = payload.offered_salary
    if payload.start_date is not None:
        placement.start_date = payload.start_date
        try:
            _sync_referral_reward_eligible_at(db, placement)
        except Exception:
            pass
    if placement.offered_salary is None:
        raise HTTPException(
            status_code=422, detail="Gaji yang ditawarkan wajib diisi sebelum kirim penawaran"
        )
    if not get_app_settings().email_enabled:
        raise HTTPException(
            status_code=422,
            detail=(
                "SMTP belum dikonfigurasi -- hubungi admin platform untuk "
                "mengaktifkan pengiriman email"
            ),
        )

    return_emails = require_return_emails(db)
    pdf_bytes = _offering_letter_pdf(
        db, placement, candidate, jo, client, float(placement.offered_salary)
    )
    file_name = f"offering-{placement.id}.pdf"
    object_key = storage.new_object_key(f"offerings/{placement.id}", file_name)
    storage.put_object(object_key, pdf_bytes, "application/pdf")
    placement.offering_letter_object_key = object_key

    request = send_placement_offering(
        db,
        placement.id,
        pdf_bytes=pdf_bytes,
        file_name=file_name,
        title=f"Surat Penawaran Kerja - {candidate.full_name} - {jo.title}",
        signer_name=payload.signer_name,
        signer_email=payload.signer_email,
    )

    tenant = db.get(Tenant, placement.tenant_id)
    tenant_name = tenant.name if tenant else "perusahaan kami"
    sign_note = (
        f"\n\nAnda juga bisa menandatangani secara elektronik lewat tautan berikut: "
        f"{request.sign_url}"
        if request.sign_url
        else ""
    )
    send_raw_email_with_attachment(
        payload.signer_email,
        f"Surat Penawaran Kerja - {jo.title} di {tenant_name}",
        (
            f"Selamat, {candidate.full_name}!\n\n"
            f"{tenant_name} dengan senang hati menawarkan Anda posisi {jo.title} "
            f"di {client.name}.\n\n"
            "Terlampir Surat Penawaran Kerja yang memuat rincian penawaran. Mohon "
            "ditinjau dengan saksama. Apabila Anda menyetujui penawaran ini, silakan "
            "menandatangani dokumen tersebut dan mengirimkan kembali salinan yang "
            f"telah ditandatangani ke {return_emails}.{sign_note}\n\n"
            "Apabila ada pertanyaan atau membutuhkan klarifikasi lebih lanjut, "
            "jangan ragu menghubungi tim HR kami.\n\n"
            f"Kami berharap Anda dapat bergabung bersama {tenant_name}."
        ),
        attachment_bytes=pdf_bytes,
        attachment_filename=file_name,
        attachment_maintype="application",
        attachment_subtype="pdf",
    )

    candidate.status = CandidateStatus.offered
    # PRD v3.1 Patch 2: sebelum ini Placement dibuat langsung dgn status
    # default `proposed`, jadi tidak perlu transisi eksplisit di sini. Sekarang
    # default-nya `sourced` -> wajib set eksplisit, kalau tidak placement tidak
    # akan pernah maju sama sekali meski surat penawaran sudah terkirim.
    #
    # Langsung ke `hired` (bukan `offering`) -- alur nyata MYOHRIS (rujukan
    # 2026-09-07): "offering" adalah tahap PERSIAPAN sebelum surat benar-benar
    # dikirim (staf pindah manual ke sini lewat dropdown Kanban sambil
    # menyiapkan detail gaji/durasi); begitu aksi "Send Offering" ini selesai
    # (surat ter-generate + terkirim), itulah yang MENYELESAIKAN tahap
    # offering, bukan cuma memasukinya -- jadi placement lompat ke `hired`,
    # tidak berhenti di `offering` menunggu pemindahan manual lagi.
    placement.status = PlacementStatus.hired
    if jo.status in (JobOrderStatus.open, JobOrderStatus.screening, JobOrderStatus.interview):
        jo.status = JobOrderStatus.offering
    db.commit()
    audit.log_event(
        db,
        action="recruitment.offering_sent",
        entity_type="placement",
        entity_id=placement.id,
        detail={"candidate_id": str(candidate.id), "job_order_id": str(jo.id)},
    )
    return request


def record_offering_call(db: Session, placement_id: str) -> Placement:
    """Fase 21 item 2: catat aksi "offering call" sebagai aksi terpisah,
    independen dari `send_offering_letter` di atas — klien bisa pilih call
    saja, letter saja, atau keduanya (sebelumnya cuma letter yang tercatat)."""
    placement = _get_placement(db, placement_id)
    placement.offering_call_done = True
    placement.offering_call_at = datetime.now(UTC)
    db.commit()
    db.refresh(placement)
    audit.log_event(
        db,
        action="recruitment.offering_call_recorded",
        entity_type="placement",
        entity_id=placement.id,
    )
    return placement


def offering_summary(db: Session) -> dict:
    """Ringkasan pipeline offering — dipakai widget "Offering" di Recruitment.

    "Aktif" = surat penawaran sudah dibuat (`offering_letter_object_key` terisi).
    "Menunggu ttd" = permintaan TTE-nya masih berstatus terkirim/dilihat (belum
    ditandatangani/ditolak/kedaluwarsa). Ambil `EsignRequest` TERBARU per placement
    (bisa lebih dari satu kalau pernah expired/declined lalu dikirim ulang).
    """
    from app.modules.esign.models import EsignRequest, EsignStatus

    placements = (
        db.execute(select(Placement).where(Placement.offering_letter_object_key.is_not(None)))
        .scalars()
        .all()
    )
    items: list[dict] = []
    awaiting = 0
    for placement in placements:
        candidate = db.get(Candidate, placement.candidate_id)
        jo = db.get(JobOrder, placement.job_order_id)
        if candidate is None or jo is None:
            continue
        client = db.get(Client, jo.client_id)
        latest_request = db.scalars(
            select(EsignRequest)
            .where(EsignRequest.placement_id == placement.id)
            .order_by(EsignRequest.created_at.desc())
            .limit(1)
        ).first()
        esign_status = latest_request.status.value if latest_request else None
        if latest_request and latest_request.status in (EsignStatus.sent, EsignStatus.viewed):
            awaiting += 1
        items.append(
            {
                "placement_id": placement.id,
                "candidate_name": candidate.full_name,
                "job_order_title": jo.title,
                "client_name": client.name if client else "-",
                "offered_salary": (
                    float(placement.offered_salary)
                    if placement.offered_salary is not None
                    else None
                ),
                "esign_status": esign_status,
            }
        )
    items.sort(key=lambda i: i["candidate_name"])
    return {"total_active": len(items), "awaiting_signature": awaiting, "items": items}


# ---------- Interview Schedules — PRD v3.0 Recruitment ----------


def create_interview(
    db: Session, payload: InterviewScheduleCreate, created_by=None
) -> InterviewSchedule:
    candidate = _get_candidate(db, str(payload.candidate_id))
    jo = _get_job_order(db, str(payload.job_order_id))
    ensure_tenant_user(db, payload.interviewer_id)
    sched = InterviewSchedule(
        candidate_id=candidate.id,
        job_order_id=jo.id,
        interviewer_id=payload.interviewer_id,
        scheduled_at=payload.scheduled_at,
        location=payload.location,
        meeting_url=payload.meeting_url,
        interview_type=payload.interview_type,
        created_by=created_by,
    )
    db.add(sched)
    db.commit()
    db.refresh(sched)
    try:
        audit.log_event(
            db,
            action="interview.scheduled",
            entity_type="job_order",
            entity_id=str(jo.id),
            detail={"candidate_id": str(candidate.id), "scheduled_at": str(sched.scheduled_at)},
        )
    except Exception:
        pass
    _notify_interview_scheduled(db, jo=jo, candidate=candidate, sched=sched)
    return sched


def _notify_interview_scheduled(db: Session, *, jo, candidate, sched) -> None:
    """Notif in-app + email ke interviewer + pesan sistem di channel JO
    (PRD v3.0 §4). Best-effort — kegagalan notifikasi tidak boleh
    mematahkan penjadwalan interview yang sudah tersimpan.

    `scheduled_at` tersimpan UTC (aware); ditampilkan dalam WIB (UTC+7,
    tanpa DST) karena teks ini dibaca langsung oleh recruiter, bukan
    di-render ulang di frontend seperti field API lain.
    """
    scheduled_at = sched.scheduled_at
    if scheduled_at.tzinfo is None:
        scheduled_at = scheduled_at.replace(tzinfo=UTC)
    local_dt = scheduled_at.astimezone(timezone(timedelta(hours=7)))
    when = local_dt.strftime("%d %b %Y %H:%M") + " WIB"
    if sched.interviewer_id:
        try:
            from app.modules.notifications.service import notify

            notify(
                db,
                user_id=sched.interviewer_id,
                title=f"Interview dijadwalkan: {candidate.full_name}",
                body=f"JO {jo.title} — {when}" + (f" · {sched.location}" if sched.location else ""),
                category="interview",
                entity_type="interview_schedule",
                entity_id=sched.id,
            )
        except Exception:
            pass
    try:
        from app.modules.chat.models import ChatMessage
        from app.modules.chat.service import ensure_job_order_channel

        ch = ensure_job_order_channel(db, jo)
        if ch:
            db.add(
                ChatMessage(
                    channel_id=ch.id,
                    sender_id=ch.created_by_id,
                    content=(
                        f"📅 Interview dijadwalkan untuk {candidate.full_name} — {when}"
                        + (f" di {sched.location}" if sched.location else "")
                    ),
                    message_type="system",
                    tenant_id=ch.tenant_id,
                )
            )
            db.commit()
    except Exception:
        db.rollback()
    _send_interview_ics_invite(db, jo=jo, candidate=candidate, sched=sched)


def _send_interview_ics_invite(db: Session, *, jo, candidate, sched) -> None:
    """Fase 21 item 5: invite `.ics` ke kandidat + interviewer via email
    (bukan OAuth Google — lihat catatan di `calendar_invite.py`). Best-effort,
    sama seperti sisa `_notify_interview_scheduled`; tanpa SMTP dikonfigurasi
    `send_raw_email_with_attachment` sudah no-op senyap sendiri."""
    try:
        from app.modules.auth.models import User
        from app.modules.notifications.service import send_raw_email_with_attachment
        from app.modules.recruitment.calendar_invite import build_interview_ics

        attendee_emails = [e for e in [candidate.email] if e]
        organizer_email = None
        if sched.interviewer_id:
            interviewer = db.get(User, sched.interviewer_id)
            if interviewer and interviewer.email:
                organizer_email = interviewer.email
                attendee_emails.append(interviewer.email)

        ics_bytes = build_interview_ics(
            sched,
            candidate_name=candidate.full_name,
            job_order_title=jo.title,
            organizer_email=organizer_email,
            attendee_emails=attendee_emails,
        )
        subject = f"Undangan Interview — {candidate.full_name} ({jo.title})"
        body = (
            f"Interview untuk posisi {jo.title} telah dijadwalkan.\n"
            "File .ics terlampir bisa ditambahkan ke Google Calendar, Outlook, "
            "atau kalender apa pun."
        )
        for email in attendee_emails:
            send_raw_email_with_attachment(
                email,
                subject,
                body,
                attachment_bytes=ics_bytes,
                attachment_filename="interview.ics",
                attachment_maintype="text",
                attachment_subtype="calendar",
                attachment_params={"method": "REQUEST", "name": "interview.ics"},
            )
    except Exception:
        # Best-effort (jangan gagalkan penjadwalan interview kalau invite-nya
        # error), TAPI tetap harus tercatat -- sebelumnya silent `pass` bikin
        # kandidat/interviewer tidak dapat invite tanpa jejak sama sekali.
        logger.exception(
            "Gagal kirim invite .ics interview untuk kandidat %s (JO %s)",
            candidate.id,
            jo.id,
        )


def list_interviews(db: Session, job_order_id: str | None = None) -> list[InterviewSchedule]:
    stmt = select(InterviewSchedule).order_by(InterviewSchedule.scheduled_at.desc())
    if job_order_id:
        stmt = stmt.where(InterviewSchedule.job_order_id == parse_uuid(job_order_id))
    return list(db.execute(stmt).scalars())


def update_interview(
    db: Session, interview_id: str, payload: InterviewScheduleUpdate
) -> InterviewSchedule:
    sched = db.get(InterviewSchedule, parse_uuid(interview_id))
    if not sched:
        raise HTTPException(status_code=404, detail="Interview tidak ditemukan")
    data = payload.model_dump(exclude_unset=True)
    if data.get("interviewer_id") is not None:
        ensure_tenant_user(db, data["interviewer_id"])
    for field, value in data.items():
        setattr(sched, field, value)
    db.commit()
    db.refresh(sched)
    return sched


# ---------- AI Matching Native — PRD v3.0 Recruitment ----------


def _candidate_profile(db: Session, candidate: Candidate) -> dict:
    """Profil kandidat untuk matching, sumber utama `CvIntake.extracted` JSON
    terstruktur (menutup gap audit `ai/service.py:64` — bukan `cv_text` mentah),
    fallback field `Candidate` mentah bila belum ada intake."""
    intake = db.execute(
        select(CvIntake)
        .where(CvIntake.candidate_id == candidate.id, CvIntake.extracted.is_not(None))
        .order_by(CvIntake.created_at.desc())
        .limit(1)
    ).scalar_one_or_none()
    data: dict = {}
    if intake and intake.extracted:
        try:
            data = json.loads(intake.extracted)
        except (json.JSONDecodeError, TypeError):
            data = {}

    skills = [str(s) for s in (data.get("skills") or [])] or (candidate.skills or "").split()
    experience = data.get("experience") or []
    certifications = [
        str(c.get("nama")) for c in (data.get("certifications") or []) if c.get("nama")
    ]
    domisili = data.get("domisili") or candidate.city
    readiness = data.get("readiness") or (intake.readiness if intake else None)
    expected_salary = data.get("expected_salary") or (
        float(candidate.expected_salary) if candidate.expected_salary else None
    )

    text_parts = [data.get("summary") or ""]
    if skills:
        text_parts.append("Skill: " + ", ".join(skills))
    for exp in experience[:5]:
        text_parts.append(
            (
                f"{exp.get('posisi') or ''} di {exp.get('perusahaan') or ''}. "
                f"{exp.get('ringkasan') or ''}"
            ).strip()
        )
    if certifications:
        text_parts.append("Sertifikasi: " + ", ".join(certifications))
    text = "\n".join(p for p in text_parts if p) or candidate.full_name

    return {
        "text": text,
        "skills": [s.lower() for s in skills],
        "domisili": (domisili or "").lower(),
        "readiness": readiness,
        "expected_salary": expected_salary,
        "certifications": [c.lower() for c in certifications],
    }


def _cosine(a: list[float], b: list[float]) -> float:
    if len(a) != len(b):
        return 0.0
    dot = sum(x * y for x, y in zip(a, b, strict=True))
    norm_a = math.sqrt(sum(x * x for x in a))
    norm_b = math.sqrt(sum(x * x for x in b))
    if not norm_a or not norm_b:
        return 0.0
    return dot / (norm_a * norm_b)


def _rule_reasons(jo: JobOrder, profile: dict) -> list[dict]:
    """Bonus aturan sebagai alasan berpoin -- sumber tunggal untuk skor DAN
    penjelasannya, supaya yang ditampilkan ke recruiter selalu sama dengan
    yang dihitung."""
    reasons: list[dict] = []
    jo_blob = f"{jo.title or ''} {jo.requirements or ''}".lower()
    if profile["domisili"] and profile["domisili"] in jo_blob:
        reasons.append({"label": f"Domisili cocok ({profile['domisili'].title()})", "points": 8})
    if profile["readiness"] == "segera":
        reasons.append({"label": "Siap bergabung segera", "points": 5})
    elif profile["readiness"] == "n_minggu":
        reasons.append({"label": "Siap dalam beberapa minggu", "points": 2})
    salary = profile["expected_salary"]
    if salary and jo.salary_min and jo.salary_max:
        try:
            if float(jo.salary_min) <= float(salary) <= float(jo.salary_max):
                reasons.append({"label": "Ekspektasi gaji dalam rentang", "points": 7})
            else:
                reasons.append({"label": "Ekspektasi gaji di luar rentang", "points": 0})
        except (TypeError, ValueError):
            pass
    return reasons


def _missing_requirements(jo: JobOrder, profile: dict) -> list[str]:
    missing: list[str] = []
    if jo.requirements and "k3" in jo.requirements.lower():
        blob = " ".join(profile["skills"] + profile["certifications"])
        if "k3" not in blob:
            missing.append("sertifikasi K3")
    return missing


def _llm_rerank_explain(jo: JobOrder, entries: list[tuple[Candidate, dict]]) -> dict:
    """Satu panggilan LLM untuk explain top kandidat (PRD §4 — LLM rerank).
    Gagal apapun (AI belum dikonfigurasi/provider error) → dict kosong,
    caller fallback ke explain deterministik. Tidak boleh mematahkan matching."""
    if not entries:
        return {}
    system = (
        "Anda asisten rekrutmen. Untuk tiap kandidat, jelaskan singkat (<=15 kata, "
        "Bahasa Indonesia) mengapa cocok untuk job order ini berdasarkan profil yang diberikan. "
        'Balas HANYA JSON: {"explanations": {"<candidate_id>": "<alasan singkat>"}}'
    )
    user_payload = {
        "job_order": {"title": jo.title, "requirements": jo.requirements},
        "candidates": [
            {
                "candidate_id": str(cand.id),
                "skills": profile["skills"][:10],
                "text": profile["text"][:500],
            }
            for cand, profile in entries
        ],
    }
    try:
        result = chat_completion(
            system,
            json.dumps(user_payload, ensure_ascii=False),
            feature="recruitment.match_explain",
        )
        explanations = result.get("explanations", {}) if isinstance(result, dict) else {}
        return {str(k): str(v) for k, v in explanations.items()}
    except Exception:  # noqa: BLE001 - AI rerank tidak boleh mematahkan matching
        return {}


def match_candidates(
    db: Session,
    job_order_id: str,
    top_k: int = 50,
    *,
    billable: bool = False,
    include_blacklisted: bool = False,
) -> list[dict]:
    """Matching native 0-100: embedding cosine (bila AI aktif) + rules
    (domisili, readiness, expected_salary) + LLM rerank explain untuk top hasil.
    Fallback deterministik (skills overlap) bila AI belum dikonfigurasi/gagal.

    `billable=True` (dipanggil dari POST /match) mencatat audit event
    `recruitment.match_executed` — sumber hitung metered 2k/match (PRD v3.0
    §2). GET /matches (filter min_score) sengaja tidak dihitung: tanpa cache
    hasil, endpoint itu mengeksekusi ulang algoritma yang sama tiap panggilan
    — menghitungnya sebagai billable akan menagih per-poll, bukan per-JO
    sesuai PRD. Known limitation: begitu hasil match di-cache/disimpan,
    revisit titik ini.
    """
    jo = _get_job_order(db, job_order_id)
    if billable:
        # Gerbang metered (Opsi G): cek saldo sebelum embedding/LLM berjalan.
        from app.modules.billing.service import assert_metered_allowed

        assert_metered_allowed(db, 2_000)
    candidates = list(
        db.execute(
            select(Candidate).where(Candidate.status != CandidateStatus.archived).limit(500)
        ).scalars()
    )
    # Fase 29 lanjutan: kandidat ter-blacklist dibuang SEBELUM embedding/LLM
    # (hemat biaya), kecuali diminta eksplisit lewat `include_blacklisted`.
    blacklisted = blacklist_matching.blacklisted_ids(db, candidates)
    if not include_blacklisted:
        candidates = [c for c in candidates if c.id not in blacklisted]
    profiles = [_candidate_profile(db, cand) for cand in candidates]

    jo_text = "\n".join(filter(None, [jo.title, jo.description, jo.requirements])) or (
        jo.title or ""
    )
    jo_vec: list[float] | None = None
    cand_vecs: list[list[float]] | None = None
    if ai_configured() and jo_text.strip():
        try:
            vectors = embed_texts(
                [jo_text] + [p["text"] for p in profiles], feature="recruitment.match_embedding"
            )
            jo_vec, cand_vecs = vectors[0], vectors[1:]
        except Exception:  # noqa: BLE001 - AI gagal → fallback heuristik, jangan putus matching
            jo_vec, cand_vecs = None, None

    jo_skills = set((jo.requirements or jo.title or "").lower().split())
    scored: list[tuple[Candidate, int, dict, list[dict]]] = []
    for idx, cand in enumerate(candidates):
        profile = profiles[idx]
        matched = sorted(jo_skills & set(profile["skills"]))
        if jo_vec is not None and cand_vecs is not None:
            similarity = max(0.0, _cosine(jo_vec, cand_vecs[idx]))
            base = round(similarity * 80)
            base_reason = {"label": f"Kemiripan profil dengan job order ({similarity:.0%})"}
        else:
            base = min(80, 50 + len(matched) * 10) if jo_skills else 50
            base_reason = {
                "label": f"Skill cocok: {', '.join(matched)}" if matched else "Skor dasar"
            }
        reasons = [{**base_reason, "points": base}, *_rule_reasons(jo, profile)]
        raw = sum(r["points"] for r in reasons)
        score = max(0, min(100, raw))
        if raw > score:
            reasons.append({"label": "Dibatasi maksimum 100", "points": score - raw})
        scored.append((cand, score, profile, reasons))

    scored.sort(key=lambda row: row[1], reverse=True)
    top = scored[:top_k]

    explains: dict[str, str] = {}
    if jo_vec is not None and top:
        explains = _llm_rerank_explain(jo, [(cand, profile) for cand, _, profile, _ in top[:10]])

    results: list[dict] = []
    for cand, score, profile, reasons in top:
        explain = explains.get(str(cand.id))
        source = "ai" if explain else "rules"
        if not explain:
            matched = sorted(jo_skills & set(profile["skills"]))
            explain = f"skill cocok: {', '.join(matched)}" if matched else "kecocokan umum"
        results.append(
            {
                "candidate_id": cand.id,
                "match_score": score,
                "explain": explain,
                # ai = kalimat dari LLM (diberi label di UI); rules = deterministik.
                "explain_source": source,
                "is_blacklisted": cand.id in blacklisted,
                # Rincian skor deterministik: Σ points == match_score.
                "reasons": reasons,
                "missing": _missing_requirements(jo, profile),
            }
        )
    if billable:
        from app.modules.billing.service import charge_metered_event

        charge_metered_event(
            db,
            amount=2_000,
            ref_event="recruitment.match_executed",
            ref_entity_type="job_order",
            ref_entity_id=str(jo.id),
        )
        try:
            audit.log_event(
                db,
                action="recruitment.match_executed",
                entity_type="job_order",
                entity_id=str(jo.id),
                detail={"evaluated": len(candidates), "top_k": top_k},
            )
        except Exception:
            pass
    return results


# ---------- Program referral karyawan (Fase 27) ----------


def _add_months(d: date, months: int) -> date:
    """Tanpa dependency baru (`dateutil` tidak dipakai di mana pun di
    codebase ini) -- math bulan manual, cukup untuk kebutuhan +3 bulan."""
    month_index = d.month - 1 + months
    year = d.year + month_index // 12
    month = month_index % 12 + 1
    import calendar

    day = min(d.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def get_referral_setting(db: Session) -> ReferralProgramSetting:
    """Singleton per tenant -- buat baris default (nonaktif) kalau belum ada,
    pola sama `TenantCvBranding.get_or_create` (talentpool)."""
    setting = db.execute(select(ReferralProgramSetting)).scalars().first()
    if setting is None:
        setting = ReferralProgramSetting(is_enabled=False, reward_amount=0)
        db.add(setting)
        db.commit()
        db.refresh(setting)
    return setting


def update_referral_setting(
    db: Session, is_enabled: bool, reward_amount: float
) -> ReferralProgramSetting:
    setting = get_referral_setting(db)
    setting.is_enabled = is_enabled
    setting.reward_amount = reward_amount
    db.commit()
    db.refresh(setting)
    return setting


def _create_referral_reward_if_applicable(
    db: Session, placement: Placement, candidate: Candidate
) -> None:
    """Dipanggil dari `create_placement` -- tidak raise, best-effort seperti
    side-effect lain di fungsi itu (auto-activate client, lock CV, dst),
    supaya kegagalan di sini tidak menggagalkan pembuatan placement."""
    if candidate.referred_by_employee_id is None:
        return
    setting = get_referral_setting(db)
    if not setting.is_enabled:
        return
    existing = db.execute(
        select(ReferralReward).where(ReferralReward.placement_id == placement.id)
    ).scalar_one_or_none()
    if existing is not None:
        return
    reward = ReferralReward(
        employee_id=candidate.referred_by_employee_id,
        candidate_id=candidate.id,
        placement_id=placement.id,
        amount=setting.reward_amount,
        eligible_at=_add_months(placement.start_date, 3) if placement.start_date else None,
        status=ReferralRewardStatus.pending,
    )
    db.add(reward)
    db.commit()


def _sync_referral_reward_eligible_at(db: Session, placement: Placement) -> None:
    """Dipanggil setiap `placement.start_date` diisi/berubah (lihat
    `send_offering_letter`) -- `eligible_at` = start_date + 3 bulan."""
    if placement.start_date is None:
        return
    reward = db.execute(
        select(ReferralReward).where(
            ReferralReward.placement_id == placement.id,
            ReferralReward.status == ReferralRewardStatus.pending,
        )
    ).scalar_one_or_none()
    if reward is None:
        return
    reward.eligible_at = _add_months(placement.start_date, 3)
    db.commit()


def list_referral_rewards(db: Session, employee_id: str | None = None) -> list[ReferralReward]:
    """`pending -> eligible` dihitung on-the-fly lewat `.is_eligible`
    (properti model) -- lihat komentar di `ReferralReward`, bukan job
    terjadwal. Baris `status` tetap `pending` di DB sampai memang di-flip
    manual (mis. saat dibayar), `is_eligible` yang jadi sinyal ke UI/FE."""
    stmt = select(ReferralReward).order_by(ReferralReward.created_at.desc())
    if employee_id:
        stmt = stmt.where(ReferralReward.employee_id == parse_uuid(employee_id))
    return list(db.execute(stmt).scalars())


def mark_referral_reward_paid(db: Session, reward_id: str) -> ReferralReward:
    reward = db.get(ReferralReward, parse_uuid(reward_id))
    if reward is None:
        raise HTTPException(status_code=404, detail="Referral reward tidak ditemukan")
    if reward.status == ReferralRewardStatus.paid:
        raise HTTPException(status_code=409, detail="Referral reward sudah dibayar")
    reward.status = ReferralRewardStatus.paid
    reward.paid_at = datetime.now(UTC)
    db.commit()
    db.refresh(reward)
    audit.log_event(
        db,
        action="referral_reward.paid",
        entity_type="referral_reward",
        entity_id=reward.id,
    )
    return reward
