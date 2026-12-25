"""Router Talent Pool & CV Standardization (Fase 13, PRD §10)."""

from typing import Any

from app.core.database import get_db, parse_uuid
from app.core.permissions import (
    RECRUITMENT_ROLES,
    TALENTPOOL_BRANDING_ROLES,
    TALENTPOOL_ROLES,
)
from app.core.security import get_current_user, require_roles
from app.modules.talentpool import service
from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel
from sqlalchemy.orm import Session


class IntakeReviewIn(BaseModel):
    corrections: dict[str, Any] | None = None
    reviewed: list[str] | None = None


class FieldSettingsIn(BaseModel):
    visible_fields: list[str] | None = None


router = APIRouter(
    prefix="/talentpool",
    tags=["talentpool"],
    dependencies=[
        Depends(get_current_user),
        Depends(require_roles(*TALENTPOOL_ROLES)),
    ],
)


@router.get("")
def list_talentpool(
    q: str | None = Query(None),
    domisili: str | None = Query(None),
    skill: str | None = Query(None),
    readiness: str | None = Query(None),
    tp_status: str | None = Query(None),
    has_standard_cv: bool | None = Query(None),
    include_blacklisted: bool = Query(False),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Facet pencarian talent pool (PRD §10.5).

    `include_blacklisted=true` (Fase 29 lanjutan) hanya untuk role yang
    mengelola Blacklist (`RECRUITMENT_ROLES`, admin tenant selalu boleh --
    sama seperti `require_roles`); role talent pool lain (operations/hr)
    hanya melihat daftar yang sudah disaring."""
    if include_blacklisted and not (user.role == "admin" or user.role.value in RECRUITMENT_ROLES):
        raise HTTPException(
            status_code=403,
            detail="Role Anda tidak memiliki akses untuk menampilkan kandidat Blacklist",
        )
    return service.list_talentpool(
        db,
        q=q,
        domisili=domisili,
        skill=skill,
        readiness=readiness,
        tp_status=tp_status,
        has_standard_cv=has_standard_cv,
        include_blacklisted=include_blacklisted,
    )


@router.post("/intake", status_code=201)
async def intake_cv(
    file: UploadFile = File(...),
    consent: bool = Form(False),
    candidate_id: str | None = Form(None),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Unggah CV (PDF/DOCX/scan/foto) → pipeline ekstraksi → draft profil."""
    intake = await service.intake_cv(
        db, user=user, file=file, candidate_id=candidate_id, consent=consent
    )
    return service.serialize_intake(db, intake)


@router.get("/intake/{intake_id}")
def get_intake(intake_id: str, db: Session = Depends(get_db)):
    return service.get_intake(db, intake_id)


@router.post("/intake/{intake_id}/review")
def review_intake(
    intake_id: str,
    payload: IntakeReviewIn,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Koreksi recruiter atas draft + tandai kelompok field sudah dicek."""
    intake = service.review_intake(
        db,
        user=user,
        intake_id=intake_id,
        corrections=payload.corrections or {},
        reviewed=payload.reviewed or [],
    )
    return service.serialize_intake(db, intake)


@router.post("/intake/{intake_id}/finalize")
def finalize_intake(intake_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    """Finalisasi → render CV standar versi baru (PDF)."""
    intake = service.finalize_intake(db, user=user, intake_id=intake_id)
    return service.serialize_intake(db, intake)


@router.post("/intake/{intake_id}/reprocess")
def reprocess_intake(intake_id: str, db: Session = Depends(get_db)):
    """Jalankan ulang pipeline dengan skema/prompt terkini."""
    intake = service.reprocess_intake(db, intake_id=intake_id)
    return service.serialize_intake(db, intake)


@router.post("/candidates/{candidate_id}/standard-cv", status_code=201)
def generate_standard_cv(
    candidate_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)
):
    """Generate CV Standar langsung dari data kandidat saat ini -- untuk
    kandidat yang tidak lewat jalur unggah-CV/ekstraksi AI, atau untuk
    regenerasi versi terbaru kapan saja."""
    version = service.generate_standard_cv_from_candidate(db, user=user, candidate_id=candidate_id)
    return {"id": str(version.id), "seq": version.seq, "created_at": version.created_at}


@router.get("/candidates/{candidate_id}/standard-cv-versions")
def list_standard_cv_versions(candidate_id: str, db: Session = Depends(get_db)):
    versions = service.list_standard_cv_versions(db, candidate_id)
    return [{"id": str(v.id), "seq": v.seq, "created_at": v.created_at} for v in versions]


@router.get("/cv-versions/{version_id}/download")
def download_version(version_id: str, db: Session = Depends(get_db)):
    data, name = service.download_version(db, version_id)
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@router.post("/candidates/{candidate_id}/forget")
def forget_candidate(
    candidate_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)
):
    """Hak hapus atas permintaan subjek data (UU PDP, PRD §10.5)."""
    return service.forget_candidate(db, user=user, candidate_id=candidate_id)


# ---------- Foto kandidat untuk CV standar (toggle branding §10.3) ----------


@router.post("/candidates/{candidate_id}/photo", status_code=201)
async def upload_candidate_photo(
    candidate_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Unggah foto kandidat (PNG/JPEG ≤ 5 MB); tampil bila show_photo aktif."""
    data = await file.read()
    return service.upload_candidate_photo(
        db, user=user, candidate_id=candidate_id, data=data, mime=(file.content_type or "").lower()
    )


@router.delete("/candidates/{candidate_id}/photo")
def remove_candidate_photo(
    candidate_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)
):
    return service.remove_candidate_photo(db, user=user, candidate_id=candidate_id)


@router.get("/candidates/{candidate_id}/photo/download")
def download_candidate_photo(candidate_id: str, db: Session = Depends(get_db)):
    from app.core import storage
    from app.modules.recruitment.models import Candidate
    from fastapi import HTTPException

    candidate = db.get(Candidate, parse_uuid(candidate_id))
    if candidate is None:
        raise HTTPException(status_code=404, detail="Kandidat tidak ditemukan")
    if not candidate.photo_object_key:
        raise HTTPException(status_code=404, detail="Kandidat belum punya foto")
    data = storage.get_object(candidate.photo_object_key)
    mime = "image/png" if candidate.photo_object_key.endswith(".png") else "image/jpeg"
    return Response(content=data, media_type=mime)


@router.get("/branding")
def get_branding(db: Session = Depends(get_db)):
    return service.serialize_branding(service.get_branding(db))


@router.get("/field-settings")
def get_field_settings(db: Session = Depends(get_db)):
    return service.serialize_field_settings(service.get_field_settings(db))


@router.get("/branding/logo/download")
def download_logo(db: Session = Depends(get_db)):
    """Unduh logo branding (dipakai <img> preview & render PDF)."""
    from fastapi import HTTPException
    from fastapi.responses import Response

    branding = service.get_branding(db)
    if not branding.logo_object_key:
        raise HTTPException(status_code=404, detail="Logo belum diunggah")
    from app.core import storage

    data = storage.get_object(branding.logo_object_key)
    mime = "image/png" if branding.logo_object_key.endswith(".png") else "image/jpeg"
    return Response(content=data, media_type=mime)


# Path dinamis satu-segmen -- HARUS di paling akhir supaya tidak menabrak
# path statis satu-segmen di atas (`/branding`, `/field-settings`).
@router.get("/{candidate_id}")
def get_talentpool_detail(candidate_id: str, db: Session = Depends(get_db)):
    """Detail satu kandidat untuk halaman `/talent-pool/:id` (bentuk field
    sama seperti satu baris `GET /talentpool`)."""
    return service.get_talentpool_detail(db, candidate_id)


# Konfigurasi branding hanya admin/management.
branding_admin_router = APIRouter(
    prefix="/talentpool",
    tags=["talentpool"],
    dependencies=[Depends(get_current_user), Depends(require_roles(*TALENTPOOL_BRANDING_ROLES))],
)


@branding_admin_router.put("/branding")
def update_branding(payload: dict, db: Session = Depends(get_db), user=Depends(get_current_user)):
    b = service.update_branding(db, user=user, payload=payload or {})
    return service.serialize_branding(b)


@branding_admin_router.put("/field-settings")
def update_field_settings(
    payload: FieldSettingsIn, db: Session = Depends(get_db), user=Depends(get_current_user)
):
    settings = service.update_field_settings(
        db, user=user, visible_fields=payload.visible_fields or []
    )
    return service.serialize_field_settings(settings)


@branding_admin_router.post("/branding/logo", status_code=201)
async def upload_logo(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Unggah logo perusahaan untuk header CV standar (PNG/JPEG ≤ 2 MB)."""
    data = await file.read()
    b = service.upload_branding_logo(
        db, user=user, data=data, mime=(file.content_type or "").lower()
    )
    return service.serialize_branding(b)


@branding_admin_router.delete("/branding/logo", status_code=204)
def remove_logo(db: Session = Depends(get_db), user=Depends(get_current_user)):
    service.remove_branding_logo(db, user=user)
