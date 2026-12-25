from datetime import date, datetime
from decimal import Decimal
from typing import Annotated
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.core.validation import BoundedDate, Name200, Name255, Str50, Str60, Str255, Str500
from app.modules.clients.models import ClientStatus, DocumentType


# Batas mengikuti panjang kolom di clients/models.py (audit 2026-11-11 C11).
class ClientCreate(BaseModel):
    name: Name255
    npwp: Str50 | None = None
    address: Str500 | None = None
    pic_name: Str255 | None = None
    pic_phone: Str60 | None = None
    pic_email: Str255 | None = None
    contract_start: BoundedDate | None = None
    contract_end: BoundedDate | None = None
    lead_id: UUID | None = None


class ClientUpdate(BaseModel):
    name: Name255 | None = None
    npwp: Str50 | None = None
    address: Str500 | None = None
    pic_name: Str255 | None = None
    pic_phone: Str60 | None = None
    pic_email: Str255 | None = None
    status: ClientStatus | None = None
    contract_start: BoundedDate | None = None
    contract_end: BoundedDate | None = None


class ClientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    npwp: str | None
    address: str | None
    pic_name: str | None
    pic_phone: str | None
    pic_email: str | None
    status: ClientStatus
    contract_start: date | None
    contract_end: date | None
    lead_id: UUID | None
    created_at: datetime
    updated_at: datetime
    job_count: int = 0


class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    client_id: UUID
    document_type: DocumentType
    title: str
    version: int
    file_name: str
    mime_type: str
    file_size: int
    notes: str | None
    uploaded_at: datetime


class ClientPortalAccessOut(BaseModel):
    """Status akses portal klien -- TIDAK PERNAH menyertakan token mentah
    (itu cuma muncul sekali di response `generate_portal_access`)."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    last_accessed_at: datetime | None


Latitude = Annotated[Decimal, Field(ge=-90, le=90)]
Longitude = Annotated[Decimal, Field(ge=-180, le=180)]


class ClientSiteCreate(BaseModel):
    name: Name200
    address: Str500 | None = None
    latitude: Latitude
    longitude: Longitude
    radius_meters: int


class ClientSiteUpdate(BaseModel):
    name: Name200 | None = None
    address: Str500 | None = None
    latitude: Latitude | None = None
    longitude: Longitude | None = None
    radius_meters: int | None = None


class ClientSiteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    client_id: UUID
    name: str
    address: str | None
    latitude: Decimal
    longitude: Decimal
    radius_meters: int
    created_at: datetime


class ClientSiteWithClientOut(ClientSiteOut):
    """Dipakai `GET /clients/sites` (lintas klien) -- dropdown Karyawan
    perlu tahu lokasi itu milik klien mana."""

    client_name: str


class ClientOptionOut(BaseModel):
    """Baris dropdown lintas modul (`GET /clients/options`) -- sengaja hanya
    id + nama; NPWP, PIC, dan kontrak tetap di belakang CLIENTS_ROLES."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str


class ClientSiteOptionOut(BaseModel):
    """Baris dropdown lokasi kerja (`GET /clients/site-options`)."""

    id: UUID
    client_name: str
    name: str
    radius_meters: int
