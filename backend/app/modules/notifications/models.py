from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, String, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.core.tenancy import TenantMixin


class Notification(TenantMixin, Base):
    """Notifikasi in-app satu penerima (user_id).

    Dipakai alur cuti/izin: HR diberi tahu saat ada pengajuan baru,
    karyawan diberi tahu saat keputusan dibuat. Pengiriman email/push
    menyusul di fase berikutnya.
    """

    __tablename__ = "notifications"

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    category: Mapped[str] = mapped_column(String(50), default="leave")
    title: Mapped[str] = mapped_column(String(200))
    body: Mapped[str | None] = mapped_column(String(500))
    entity_type: Mapped[str | None] = mapped_column(String(100))
    entity_id: Mapped[UUID | None] = mapped_column(default=None)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=None)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DeviceToken(TenantMixin, Base):
    """Token push FCM per perangkat milik satu user.

    Satu user bisa punya beberapa HP; token yang sama dipindah ke user
    terakhir yang login di perangkat itu (unik per tenant). Token yang
    dinyatakan tidak terdaftar oleh FCM dihapus otomatis saat kirim.
    """

    __tablename__ = "device_tokens"
    __table_args__ = (UniqueConstraint("tenant_id", "token", name="uq_device_token_tenant_token"),)

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), index=True)
    token: Mapped[str] = mapped_column(String(512))
    platform: Mapped[str] = mapped_column(String(20), default="android")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
