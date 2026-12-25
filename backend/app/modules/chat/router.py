from fastapi import APIRouter, Depends, File, HTTPException, Query, Response, UploadFile, WebSocket
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import decode_token_payload, get_current_user, token_version_matches
from app.modules.chat import service

# Sengaja tanpa require_roles(...): Chat Workspace itu fitur Foundation
# gratis (PRD v3.0 §2.1) utk seluruh staf tenant yang login, tanpa
# pembatasan role — bukan celah RBAC yang kelewatan. Lihat audit permukaan
# RBAC di core/permissions.py.
router = APIRouter(prefix="/chat", tags=["chat"], dependencies=[Depends(get_current_user)])

# Router publik untuk WebSocket (handshake via token query, bukan Bearer header)
ws_router = APIRouter(prefix="/chat", tags=["chat"])


@ws_router.websocket("/ws")
async def chat_ws(websocket: WebSocket, token: str = Query("")):
    """WebSocket chat real-time (PRD §9.4): handshake JWT via query token."""
    from app.core.database import SessionLocal

    payload = decode_token_payload(token)
    user_id = str(payload.get("sub") or "") if payload else ""
    if not payload or not user_id:
        await websocket.close(code=1008)
        return
    # Session DB hanya untuk lookup user lalu segera ditutup: dulu session
    # (koneksi pool) ditahan sepanjang umur websocket -> tiap user chat yang
    # online memakan satu koneksi & pool habis untuk seluruh API.
    from app.modules.auth.models import User

    db = SessionLocal()
    try:
        user = db.get(User, _parse(user_id))  # type: ignore[attr-defined]
        # Cek versi token juga di sini: WS tidak lewat get_current_user, jadi
        # tanpa ini token yang sudah dicabut masih bisa membuka chat.
        # Akun tanpa tenant (platform_admin) tidak punya workspace chat — dulu
        # diberi tenant palsu "platform"; sekarang ditolak.
        active = (
            user is not None
            and user.is_active
            and user.tenant_id is not None
            and token_version_matches(payload, user)
        )
        tenant_id = str(user.tenant_id) if user is not None else ""
        user_id_str = str(user.id) if user is not None else ""
        user_name = user.full_name if user is not None else ""
    finally:
        db.close()
    if not active:
        await websocket.close(code=1008)
        return

    from app.modules.chat.ws_manager import get_hub

    hub = get_hub()
    conn = await hub.connect(
        tenant_id, user_id_str, websocket, user_name=user_name, token_payload=payload
    )
    try:
        # Protokol pesan (hello/ping/presence.set/typing.*): lihat realtime/hub.py.
        while True:
            text = await websocket.receive_text()
            if not await hub.handle(conn, text):
                break
    except Exception:  # noqa: BLE001 - WebSocketDisconnect / socket putus
        pass
    finally:
        # Di-shield: bila task koneksi dibatalkan (shutdown server), cleanup
        # presence/typing tetap tuntas -- tanpa ini user bisa "online" selamanya.
        import anyio

        with anyio.CancelScope(shield=True):
            await hub.disconnect(conn)


def _parse(value):
    import uuid as _uuid

    try:
        return _uuid.UUID(str(value))
    except (TypeError, ValueError):
        return None


@router.get("/channels")
def list_channels(db: Session = Depends(get_db), user=Depends(get_current_user)):
    return service.list_channels(db, user)


@router.get("/search")
def search_messages(
    q: str = Query(..., min_length=2),
    channel_id: str | None = Query(None),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Pencarian pesan (ILIKE) ter-scope channel yang boleh dibaca."""
    return service.search_messages(db, user, q=q, channel_id=channel_id)


@router.get("/users/search")
def search_users(
    q: str = Query("", min_length=0),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Autocomplete mention @user — ter-scope proyek untuk karyawan."""
    return service.search_users_for_mention(db, user, q=q)


@router.post("/channels", status_code=201)
def create_channel(payload: dict, db: Session = Depends(get_db), user=Depends(get_current_user)):
    name = str(payload.get("name") or "").strip()
    if not name:
        raise HTTPException(status_code=422, detail="Nama channel wajib diisi")
    ch_type = str(payload.get("channel_type") or "public")
    if ch_type not in ("public", "private", "dm", "broadcast"):
        raise HTTPException(status_code=422, detail="Tipe channel tidak valid")
    member_ids = payload.get("member_ids") or []
    ch = service.create_channel(
        db,
        user=user,
        name=name,
        channel_type=ch_type,
        member_ids=member_ids if isinstance(member_ids, list) else [],
    )
    return {"id": str(ch.id), "name": ch.name, "channel_type": ch.channel_type}


@router.post("/channels/{channel_id}/members")
def add_member(
    channel_id: str,
    payload: dict,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    new_user_id = (payload or {}).get("user_id")
    if not new_user_id:
        raise HTTPException(status_code=422, detail="user_id wajib diisi")
    return service.add_member(db, user, channel_id, new_user_id)


@router.get("/channels/{channel_id}/messages")
def list_messages(
    channel_id: str,
    response: Response,
    parent_id: str | None = Query(None),
    before_id: str | None = Query(None, description="Cursor: id pesan tertua yang sudah dimuat"),
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    messages, has_more = service.list_messages(
        db,
        user=user,
        channel_id=channel_id,
        parent_id=parent_id,
        before_id=before_id,
        limit=limit,
    )
    response.headers["X-Has-More"] = "true" if has_more else "false"
    counts = service.reply_counts(db, [m.id for m in messages]) if not parent_id else {}
    return [
        service._serialize_message(m, user.id, reply_count=counts.get(str(m.id))) for m in messages
    ]


@router.post("/channels/{channel_id}/messages", status_code=201)
def send_message(
    channel_id: str,
    payload: dict,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    content = str((payload or {}).get("content") or "")
    parent_id = (payload or {}).get("parent_id")
    file_ids = (payload or {}).get("file_ids") or []
    msg = service.send_message(
        db,
        user=user,
        channel_id=channel_id,
        content=content,
        parent_id=parent_id,
        file_ids=file_ids if isinstance(file_ids, list) else [],
    )
    return service._serialize_message(msg, user.id)


@router.post("/channels/{channel_id}/files", status_code=201)
async def upload_file(
    channel_id: str,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Upload lampiran berdiri sendiri; id-nya disertakan sebagai `file_ids`
    saat mengirim pesan (lihat `send_message`)."""
    chat_file = await service.upload_chat_file(db, user=user, channel_id=channel_id, file=file)
    return service._serialize_file(chat_file)


@router.patch("/messages/{message_id}")
def edit_message(
    message_id: str,
    payload: dict,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    content = str((payload or {}).get("content") or "").strip()
    if not content:
        raise HTTPException(status_code=422, detail="Konten tidak boleh kosong")
    msg = service.edit_message(db, user, message_id, content)
    return service._serialize_message(msg, user.id)


@router.delete("/messages/{message_id}", status_code=204)
def delete_message(message_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    service.delete_message(db, user, message_id)


@router.post("/messages/{message_id}/react")
def toggle_reaction(
    message_id: str,
    payload: dict,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    emoji = str((payload or {}).get("emoji") or "")
    if not emoji:
        raise HTTPException(status_code=422, detail="Emoji wajib diisi")
    return service.toggle_reaction(db, user, message_id, emoji)


@router.post("/channels/{channel_id}/read-all")
def mark_read(channel_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    return service.mark_all_read(db, user, channel_id)


@router.post("/messages/{message_id}/pin")
def toggle_pin(message_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    return service.toggle_pin(db, user, message_id)


@router.get("/channels/{channel_id}/pinned")
def list_pinned(channel_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)):
    return service.list_pinned_messages(db, user, channel_id)


@router.put("/channels/{channel_id}/notify-level")
def set_notify_level(
    channel_id: str,
    payload: dict,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    level = str((payload or {}).get("level") or "")
    return service.set_notify_level(db, user, channel_id, level)


@router.post("/messages/{message_id}/actions/{action_id}")
def handle_card_action(
    message_id: str,
    action_id: str,
    payload: dict,
    db: Session = Depends(get_db),
    user=Depends(get_current_user),
):
    """Eksekusi aksi kartu interaktif (PR/payroll) dari chat."""
    note = (payload or {}).get("note")
    return service.handle_card_action(
        db, user=user, message_id=message_id, action_id=action_id, note=note
    )


# ---------- Fase 12: AI Kolaborasi ----------

ai_router = APIRouter(prefix="/chat", tags=["chat-ai"])


@ai_router.post("/messages/{message_id}/summarize")
def summarize_thread(
    message_id: str, db: Session = Depends(get_db), user=Depends(get_current_user)
):
    """Rangkum thread menjadi poin keputusan/tugas; balasan diposting AEOS."""
    return service.summarize_thread(db, user=user, root_message_id=message_id)


@ai_router.get("/digest")
def daily_digest(db: Session = Depends(get_db), user=Depends(get_current_user)):
    """Digest harian deterministik: approval menunggu, SLA, kontrak, invoice."""
    from app.modules.ai import collab

    return collab.daily_digest(db, user)


@ai_router.post("/ask")
def ask_aeos(payload: dict, db: Session = Depends(get_db), user=Depends(get_current_user)):
    """Tanya @AEOS langsung tanpa channel (UI ringan)."""
    from app.modules.ai import collab

    question = str((payload or {}).get("question") or "").strip()
    return collab.answer_question(db, user, question)
