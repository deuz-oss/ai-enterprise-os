from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.database import get_db
from app.core.security import get_current_user, require_tenant_user
from app.modules.notifications import service
from app.modules.notifications.schemas import (
    DeviceTokenIn,
    DeviceTokenRemoveIn,
    NotificationOut,
    PushStatusOut,
    UnreadCountOut,
)

# Notifikasi in-app milik akun yang sedang login (pola sama dengan /me/*).
router = APIRouter(
    prefix="/me/notifications",
    tags=["selfservice"],
    dependencies=[Depends(get_current_user), Depends(require_tenant_user())],
)


@router.get("", response_model=list[NotificationOut])
def list_notifications(
    unread_only: bool = Query(False),
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return service.list_own(db, current_user, unread_only=unread_only)


@router.get("/unread-count", response_model=UnreadCountOut)
def count_unread(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    # Safety-net digest kepatuhan mingguan (AI #4): badge ini dimuat admin/HR
    # di setiap halaman, jadi digest minggu berjalan pasti terbuat walau cron
    # `run-weekly-digest` tidak terpasang. Cek idempotensinya satu query.
    if getattr(current_user.role, "value", current_user.role) in ("admin", "hr"):
        try:
            from app.modules.hrd.compliance_digest import send_weekly_digest

            send_weekly_digest(db)
        except Exception:  # noqa: BLE001 - badge notifikasi tidak boleh gagal karena digest
            db.rollback()
    return UnreadCountOut(count=service.unread_count(db, current_user))


@router.post("/read-all")
def read_all(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    return {"marked": service.mark_all_read(db, current_user)}


@router.post("/{notification_id}/read", response_model=NotificationOut)
def mark_read(
    notification_id: str,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return service.mark_read(db, current_user, notification_id)


# ---------- Push notifikasi (token perangkat FCM) ----------


@router.get("/push", response_model=PushStatusOut)
def push_status(current_user=Depends(get_current_user), db: Session = Depends(get_db)):
    """Status push: aktif di server atau belum, dan jumlah perangkat terdaftar."""
    return PushStatusOut(
        enabled=get_settings().push_enabled,
        devices=service.own_device_count(db, current_user),
    )


@router.post("/devices", response_model=PushStatusOut)
def register_device(
    payload: DeviceTokenIn,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """App mobile mendaftarkan token FCM-nya setelah login."""
    count = service.register_device(db, current_user, payload.token, payload.platform)
    return PushStatusOut(enabled=get_settings().push_enabled, devices=count)


@router.post("/devices/remove", status_code=204)
def remove_device(
    payload: DeviceTokenRemoveIn,
    current_user=Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lepas token perangkat (mis. saat logout) supaya push berhenti."""
    service.unregister_device(db, current_user, payload.token)
