from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    hash_password,
    revoke_user_tokens,
    verify_and_update_password,
    verify_password,
)
from app.core.tenancy import get_tenant
from app.modules.auth.models import PasswordResetToken, User, UserRole
from app.modules.auth.schemas import UserCreate


def _find_users_by_email_unfiltered(db: Session, email: str) -> list[User]:
    """Cari user by email TANPA filter tenant (opsi eksekusi eksplisit).

    Tidak peka huruf besar/kecil: dulu cek keunikan memakai email persis
    seperti diketik (`Victim@x.com`) sementara yang disimpan huruf kecil,
    sehingga admin tenant bisa membuat duplikat email akun tenant lain dan
    login korban selamanya 409.
    """
    stmt = (
        select(User)
        .where(func.lower(User.email) == email.strip().lower())
        .execution_options(include_with_loader_criteria=False)
    )
    return list(db.scalars(stmt).all())


def get_by_email(db: Session, email: str) -> User | None:
    """Cek keunikan email secara global — abaikan konteks tenant."""
    users = _find_users_by_email_unfiltered(db, email)
    return users[0] if users else None


def ensure_tenant_user(db: Session, user_id) -> None:
    """Tolak ID akun yang bukan milik tenant aktif (422).

    Model `User` tidak memakai `TenantMixin` (akun platform tanpa tenant),
    jadi FK ke users.id (pewawancara, pemilik lead) tidak tersaring otomatis:
    tanpa cek ini tenant bisa menunjuk akun tenant lain sebagai pewawancara
    dan undangan interview (nama kandidat) terkirim ke luar tenant.
    """
    if user_id is None:
        return
    from app.core.database import parse_uuid

    target = db.execute(
        select(User)
        .where(User.id == parse_uuid(str(user_id)))
        .execution_options(include_with_loader_criteria=False)
    ).scalar_one_or_none()
    if target is None or target.tenant_id != get_tenant():
        raise HTTPException(status_code=422, detail="Pengguna tidak ditemukan di tenant ini")


def create_user(db: Session, payload: UserCreate, tenant_id=None) -> User:
    """Buat akun baru.

    - Dari admin tenant (konteks tenant aktif): tenant_id otomatis diinjeksi.
    - Dari provisioning platform: tenant_id wajib eksplisit.
    - Email dicek unik secara global agar alur login tanpa subdomain tetap
      sederhana (batasan v1 multi-tenant).
    """
    if len(payload.password) < 8:
        raise HTTPException(status_code=422, detail="Password minimal 8 karakter")
    # platform_admin hanya boleh akun tanpa tenant (bootstrap/seed platform).
    # Tanpa cek ini admin tenant bisa POST /auth/register role=platform_admin
    # lalu lolos `require_platform_admin()` -> kuasai /platform/* lintas tenant.
    if payload.role == UserRole.platform_admin and (
        tenant_id is not None or get_tenant() is not None
    ):
        raise HTTPException(status_code=422, detail="Role tidak valid untuk akun ini")
    if get_by_email(db, payload.email) is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email sudah terdaftar")
    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name,
        role=payload.role,
        hashed_password=hash_password(payload.password),
        tenant_id=tenant_id,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def authenticate(db: Session, email: str, password: str) -> User | None:
    users = _find_users_by_email_unfiltered(db, email)
    # Email unik global dijaga oleh create_user, tapi antisipasi bila data
    # lama/seed menghasilkan lebih dari satu akun dengan email sama.
    if len(users) > 1:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email dipakai di lebih dari satu tenant; gunakan portal tenant masing-masing",
        )
    user = users[0] if users else None
    if user is None or not user.is_active:
        return None
    ok, new_hash = verify_and_update_password(password, user.hashed_password)
    if not ok:
        return None
    if new_hash is not None:
        # Hash lama pakai parameter usang (mis. rounds rendah) -- simpan
        # ulang dengan parameter saat ini, transparan bagi user.
        user.hashed_password = new_hash
        db.commit()
    return user


def issue_password_reset_token(db: Session, user: User) -> str:
    """Buat token reset satu kali pakai untuk user; kembalikan token mentah.

    Token mentah hanya tampil sekali (diteruskan admin ke user via kanal
    out-of-band); database menyimpan hash SHA-256-nya.
    """
    import hashlib
    from uuid import uuid4

    settings = get_settings()
    raw = f"{user.id}-{uuid4().hex}"
    token_hash = hashlib.sha256(raw.encode()).hexdigest()
    db.add(
        PasswordResetToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=datetime.now(UTC) + timedelta(minutes=settings.password_reset_ttl_min),
        )
    )
    # Batasi riwayat: token lama/terpakai milik user yang sama dibuang.
    for stale in db.scalars(
        select(PasswordResetToken).where(PasswordResetToken.user_id == user.id)
    ).all():
        if stale.token_hash != token_hash:
            db.delete(stale)
    db.commit()
    return raw


def consume_password_reset_token(db: Session, raw_token: str, new_password: str) -> User:
    """Validasi & pakai token reset, lalu ganti password pemiliknya."""
    import hashlib

    if len(new_password) < 8:
        raise HTTPException(status_code=422, detail="Password minimal 8 karakter")
    token_hash = hashlib.sha256(raw_token.encode()).hexdigest()
    row = db.scalars(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
    ).first()
    # SQLite menyimpan tz-aware sebagai naive — samakan basis perbandingan.
    now = (
        datetime.now(UTC).replace(tzinfo=None)
        if row and row.expires_at.tzinfo is None
        else datetime.now(UTC)
    )
    if row is None or row.used_at is not None or row.expires_at < now:
        raise HTTPException(status_code=422, detail="Token tidak valid atau kedaluwarsa")
    user = db.get(User, row.user_id)
    if user is None or not user.is_active:
        raise HTTPException(status_code=404, detail="Akun tidak ditemukan")
    user.hashed_password = hash_password(new_password)
    # Siapa pun yang memegang token lama (mis. pencuri password) ikut keluar.
    revoke_user_tokens(user)
    row.used_at = datetime.now(UTC)
    db.commit()
    db.refresh(user)
    return user


def change_own_password(db: Session, user: User, old_password: str, new_password: str) -> None:
    """User aktif mengganti password sendiri; wajib tahu password lama."""
    if not verify_password(old_password, user.hashed_password):
        raise HTTPException(status_code=422, detail="Password lama salah")
    if len(new_password) < 8:
        raise HTTPException(status_code=422, detail="Password minimal 8 karakter")
    user.hashed_password = hash_password(new_password)
    # Semua sesi lain keluar; endpoint mengembalikan token baru untuk sesi ini.
    revoke_user_tokens(user)
    db.commit()
