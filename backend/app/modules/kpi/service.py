"""Logika modul KPI: peran, alur persetujuan, check-in, papan, review kuartal.

## Siapa boleh apa (semua bisa diatur di Pengaturan KPI)

- **Admin KPI** = role `admin`/`management`: kelola pengaturan, departemen,
  periode; boleh menyusun KPI departemen mana pun.
- **Koordinator** = `KpiSettings.coordinator_user_id` (bila kosong: admin
  KPI): mereview pengajuan, mengembalikan per KPI, mengisi catatan review.
- **Direksi** = `KpiSettings.director_user_ids` (bila kosong: role
  `management`/`admin`): mengunci KPI, membuka kunci, menyetujui skor kuartal.
- **Head departemen** = `KpiDepartment.head_user_id`: menyusun & mengajukan
  KPI departemennya, check-in semua KPI departemennya, mengisi review.
- **PIC** = `KpiItem.pic_user_id`: check-in KPI miliknya.
- Staf lain (bukan karyawan outsourcing) boleh melihat; bila visibilitas
  diatur "own", staf hanya melihat departemen yang ia pimpin / jadi PIC.
"""

from __future__ import annotations

import json
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from decimal import Decimal
from uuid import UUID
from zoneinfo import ZoneInfo

from app.core.tenancy import get_tenant
from app.modules.auth.models import User, UserRole
from app.modules.kpi import scoring
from app.modules.kpi.models import (
    ItemReviewStatus,
    KpiActivity,
    KpiCheckin,
    KpiDepartment,
    KpiItem,
    KpiObjective,
    KpiPeriod,
    KpiReview,
    KpiReviewAction,
    KpiSettings,
    KpiVisibility,
    ObjectiveStatus,
    ReviewStatus,
)
from app.modules.kpi.schemas import (
    ActivityOut,
    BoardDeptOut,
    BoardItemOut,
    BoardOut,
    CheckinIn,
    CheckinOut,
    CheckRow,
    DepartmentIn,
    DepartmentOut,
    ItemIn,
    ItemOut,
    ItemUpdate,
    KpiMeOut,
    KpiSettingsIn,
    KpiSettingsOut,
    ObjectiveOut,
    PeriodIn,
    PeriodOut,
    PeriodUpdate,
    PersonOut,
    ReviewActionIn,
    ReviewActionOut,
    ReviewActionUpdate,
    ReviewDecisionIn,
    ReviewItemRow,
    ReviewNotesIn,
    ReviewOut,
)
from app.modules.notifications.service import notify
from fastapi import HTTPException, status
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

_JAKARTA = ZoneInfo("Asia/Jakarta")
ADMIN_ROLES = (UserRole.admin, UserRole.management)
EDITABLE = (ObjectiveStatus.draft, ObjectiveStatus.returned)

# Contoh departemen dari mockup (Des 2026) — hanya dipakai bila admin menekan
# "Isi departemen contoh"; bebas diubah/dihapus setelahnya.
DEFAULT_DEPARTMENTS = (
    "Operations",
    "Business Development",
    "Recruitment",
    "Finance",
    "HR & GA",
)


def today() -> date:
    """Tanggal hari ini di Asia/Jakarta (dipisah supaya bisa di-patch di tes)."""
    return datetime.now(_JAKARTA).date()


def _now() -> datetime:
    return datetime.now(UTC)


def _bad(detail: str, code: int = status.HTTP_400_BAD_REQUEST) -> HTTPException:
    return HTTPException(status_code=code, detail=detail)


def _forbidden(detail: str = "Anda tidak punya akses untuk langkah ini") -> HTTPException:
    return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=detail)


def _not_found(what: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{what} tidak ditemukan")


# ---------------------------------------------------------------- pengaturan


def get_settings(db: Session) -> KpiSettings:
    row = db.execute(select(KpiSettings)).scalars().first()
    if row is None:
        row = KpiSettings(
            director_user_ids="[]",
            checkin_deadline_day=5,
            kpi_green_min=Decimal("100"),
            kpi_yellow_min=Decimal("90"),
            dept_green_min=Decimal("95"),
            dept_yellow_min=Decimal("85"),
            max_achievement_pct=Decimal("100"),
            min_kpis=4,
            max_kpis=5,
            visibility=KpiVisibility.all,
        )
        db.add(row)
        try:
            db.commit()
        except IntegrityError:
            # Request paralel lain sudah membuat baris pengaturan tenant ini.
            db.rollback()
            row = db.execute(select(KpiSettings)).scalars().first()
            if row is None:
                raise
            return row
        db.refresh(row)
    return row


def _director_ids(s: KpiSettings) -> list[UUID]:
    try:
        raw = json.loads(s.director_user_ids or "[]")
    except ValueError:
        return []
    out: list[UUID] = []
    for v in raw if isinstance(raw, list) else []:
        try:
            out.append(UUID(str(v)))
        except ValueError:
            continue
    return out


def thresholds(s: KpiSettings) -> scoring.Thresholds:
    return scoring.Thresholds(
        kpi_green_min=Decimal(s.kpi_green_min),
        kpi_yellow_min=Decimal(s.kpi_yellow_min),
        dept_green_min=Decimal(s.dept_green_min),
        dept_yellow_min=Decimal(s.dept_yellow_min),
        max_achievement_pct=Decimal(s.max_achievement_pct),
    )


def _tenant_users(db: Session, ids: set[UUID] | None = None) -> dict[UUID, User]:
    stmt = select(User).where(User.tenant_id == get_tenant())
    if ids is not None:
        ids = {i for i in ids if i}
        if not ids:
            return {}
        stmt = stmt.where(User.id.in_(ids))
    return {u.id: u for u in db.execute(stmt).scalars()}


def _name(users: dict[UUID, User], uid: UUID | None) -> str | None:
    if uid is None:
        return None
    u = users.get(uid)
    return u.full_name if u else None


def settings_out(db: Session, s: KpiSettings) -> KpiSettingsOut:
    dirs = _director_ids(s)
    users = _tenant_users(
        db, {*dirs, s.coordinator_user_id} if s.coordinator_user_id else set(dirs)
    )
    return KpiSettingsOut(
        coordinator_user_id=s.coordinator_user_id,
        coordinator_name=_name(users, s.coordinator_user_id),
        director_user_ids=dirs,
        director_names=[n for n in (_name(users, d) for d in dirs) if n],
        checkin_deadline_day=s.checkin_deadline_day,
        kpi_green_min=s.kpi_green_min,
        kpi_yellow_min=s.kpi_yellow_min,
        dept_green_min=s.dept_green_min,
        dept_yellow_min=s.dept_yellow_min,
        max_achievement_pct=s.max_achievement_pct,
        min_kpis=s.min_kpis,
        max_kpis=s.max_kpis,
        visibility=s.visibility,
    )


def _validate_people(db: Session, ids: set[UUID]) -> None:
    ids = {i for i in ids if i}
    if not ids:
        return
    found = _tenant_users(db, ids)
    staff = {uid for uid, u in found.items() if u.is_active and u.role not in (UserRole.employee,)}
    if ids - staff:
        raise _bad("Orang yang dipilih tidak ditemukan atau bukan staf aktif")


def update_settings(db: Session, ctx: Ctx, payload: KpiSettingsIn) -> KpiSettingsOut:
    if not ctx.is_admin:
        raise _forbidden("Hanya admin/management yang bisa mengubah pengaturan KPI")
    if payload.kpi_yellow_min > payload.kpi_green_min:
        raise _bad("Batas kuning KPI tidak boleh di atas batas hijau")
    if payload.dept_yellow_min > payload.dept_green_min:
        raise _bad("Batas kuning departemen tidak boleh di atas batas hijau")
    if payload.min_kpis > payload.max_kpis:
        raise _bad("Jumlah KPI minimal tidak boleh lebih dari maksimal")
    people = set(payload.director_user_ids)
    if payload.coordinator_user_id:
        people.add(payload.coordinator_user_id)
    _validate_people(db, people)
    s = ctx.settings
    s.coordinator_user_id = payload.coordinator_user_id
    s.director_user_ids = json.dumps([str(d) for d in dict.fromkeys(payload.director_user_ids)])
    s.checkin_deadline_day = payload.checkin_deadline_day
    s.kpi_green_min = payload.kpi_green_min
    s.kpi_yellow_min = payload.kpi_yellow_min
    s.dept_green_min = payload.dept_green_min
    s.dept_yellow_min = payload.dept_yellow_min
    s.max_achievement_pct = payload.max_achievement_pct
    s.min_kpis = payload.min_kpis
    s.max_kpis = payload.max_kpis
    s.visibility = payload.visibility
    db.commit()
    db.refresh(s)
    return settings_out(db, s)


# ---------------------------------------------------------------- peran


@dataclass
class Ctx:
    user: User
    settings: KpiSettings
    is_admin: bool
    is_coordinator: bool
    is_director: bool
    head_dept_ids: set[UUID] = field(default_factory=set)

    @property
    def sees_all_by_role(self) -> bool:
        return self.is_admin or self.is_coordinator or self.is_director


def context(db: Session, user: User) -> Ctx:
    if user.role == UserRole.employee:
        raise _forbidden("Modul KPI khusus staf internal")
    s = get_settings(db)
    is_admin = user.role in ADMIN_ROLES
    coord = user.id == s.coordinator_user_id if s.coordinator_user_id is not None else is_admin
    dirs = _director_ids(s)
    director = user.id in dirs if dirs else user.role in ADMIN_ROLES
    heads = set(
        db.execute(select(KpiDepartment.id).where(KpiDepartment.head_user_id == user.id))
        .scalars()
        .all()
    )
    return Ctx(
        user=user,
        settings=s,
        is_admin=is_admin,
        is_coordinator=coord,
        is_director=director,
        head_dept_ids=heads,
    )


def me(db: Session, ctx: Ctx) -> KpiMeOut:
    return KpiMeOut(
        user_id=ctx.user.id,
        full_name=ctx.user.full_name,
        is_admin=ctx.is_admin,
        is_coordinator=ctx.is_coordinator,
        is_director=ctx.is_director,
        head_department_ids=sorted(ctx.head_dept_ids, key=str),
        settings=settings_out(db, ctx.settings),
    )


def people(db: Session) -> list[PersonOut]:
    users = _tenant_users(db)
    rows = [
        PersonOut(id=u.id, full_name=u.full_name)
        for u in users.values()
        if u.is_active and u.role not in (UserRole.employee, UserRole.platform_admin)
    ]
    return sorted(rows, key=lambda p: p.full_name.lower())


def _visible_dept_ids(db: Session, ctx: Ctx, period_id: UUID | None = None) -> set[UUID] | None:
    """None = semua departemen terlihat."""
    if ctx.settings.visibility == KpiVisibility.all or ctx.sees_all_by_role:
        return None
    ids = set(ctx.head_dept_ids)
    stmt = (
        select(KpiObjective.department_id)
        .join(KpiItem, KpiItem.objective_id == KpiObjective.id)
        .where(KpiItem.pic_user_id == ctx.user.id)
    )
    if period_id is not None:
        stmt = stmt.where(KpiObjective.period_id == period_id)
    ids |= set(db.execute(stmt).scalars().all())
    return ids


def _ensure_visible(db: Session, ctx: Ctx, dept_id: UUID) -> None:
    visible = _visible_dept_ids(db, ctx)
    if visible is not None and dept_id not in visible:
        raise _forbidden("Departemen ini tidak terlihat untuk Anda")


def _is_head(ctx: Ctx, dept_id: UUID) -> bool:
    return dept_id in ctx.head_dept_ids


# ---------------------------------------------------------------- departemen


def _dept_out(d: KpiDepartment, users: dict[UUID, User]) -> DepartmentOut:
    return DepartmentOut(
        id=d.id,
        name=d.name,
        head_user_id=d.head_user_id,
        head_name=_name(users, d.head_user_id),
        sort_order=d.sort_order,
        is_active=d.is_active,
    )


def _departments(db: Session, active_only: bool = False) -> list[KpiDepartment]:
    stmt = select(KpiDepartment).order_by(KpiDepartment.sort_order, KpiDepartment.name)
    if active_only:
        stmt = stmt.where(KpiDepartment.is_active.is_(True))
    return list(db.execute(stmt).scalars())


def list_departments(db: Session, ctx: Ctx) -> list[DepartmentOut]:
    depts = _departments(db)
    users = _tenant_users(db, {d.head_user_id for d in depts if d.head_user_id})
    return [_dept_out(d, users) for d in depts]


def create_department(db: Session, ctx: Ctx, payload: DepartmentIn) -> DepartmentOut:
    if not ctx.is_admin:
        raise _forbidden("Hanya admin/management yang bisa mengelola departemen")
    if payload.head_user_id:
        _validate_people(db, {payload.head_user_id})
    d = KpiDepartment(
        name=payload.name.strip(),
        head_user_id=payload.head_user_id,
        sort_order=payload.sort_order,
        is_active=payload.is_active,
    )
    db.add(d)
    db.commit()
    db.refresh(d)
    return _dept_out(d, _tenant_users(db, {d.head_user_id} if d.head_user_id else set()))


def update_department(db: Session, ctx: Ctx, dept_id: UUID, payload: DepartmentIn) -> DepartmentOut:
    if not ctx.is_admin:
        raise _forbidden("Hanya admin/management yang bisa mengelola departemen")
    d = db.get(KpiDepartment, dept_id)
    if d is None:
        raise _not_found("Departemen")
    if payload.head_user_id:
        _validate_people(db, {payload.head_user_id})
    d.name = payload.name.strip()
    d.head_user_id = payload.head_user_id
    d.sort_order = payload.sort_order
    d.is_active = payload.is_active
    db.commit()
    db.refresh(d)
    return _dept_out(d, _tenant_users(db, {d.head_user_id} if d.head_user_id else set()))


def delete_department(db: Session, ctx: Ctx, dept_id: UUID) -> None:
    if not ctx.is_admin:
        raise _forbidden("Hanya admin/management yang bisa mengelola departemen")
    d = db.get(KpiDepartment, dept_id)
    if d is None:
        raise _not_found("Departemen")
    used = db.execute(select(KpiObjective.id).where(KpiObjective.department_id == dept_id)).first()
    if used:
        raise _bad("Departemen sudah punya sasaran KPI; nonaktifkan saja, jangan dihapus")
    db.delete(d)
    db.commit()


def seed_default_departments(db: Session, ctx: Ctx) -> list[DepartmentOut]:
    if not ctx.is_admin:
        raise _forbidden("Hanya admin/management yang bisa mengelola departemen")
    if _departments(db):
        raise _bad("Departemen sudah ada; contoh hanya untuk daftar yang masih kosong")
    for i, name in enumerate(DEFAULT_DEPARTMENTS):
        db.add(KpiDepartment(name=name, sort_order=i))
    db.commit()
    return list_departments(db, ctx)


# ---------------------------------------------------------------- periode


def _period_out(p: KpiPeriod) -> PeriodOut:
    return PeriodOut(
        id=p.id,
        year=p.year,
        name=p.name,
        company_goal=p.company_goal,
        submission_deadline=p.submission_deadline,
        is_closed=p.is_closed,
    )


def list_periods(db: Session) -> list[PeriodOut]:
    rows = db.execute(select(KpiPeriod).order_by(KpiPeriod.year.desc())).scalars()
    return [_period_out(p) for p in rows]


def _period(db: Session, period_id: UUID) -> KpiPeriod:
    p = db.get(KpiPeriod, period_id)
    if p is None:
        raise _not_found("Periode KPI")
    return p


def create_period(db: Session, ctx: Ctx, payload: PeriodIn) -> PeriodOut:
    if not ctx.is_admin:
        raise _forbidden("Hanya admin/management yang bisa membuat periode KPI")
    exists = db.execute(select(KpiPeriod.id).where(KpiPeriod.year == payload.year)).first()
    if exists:
        raise _bad(f"Periode KPI {payload.year} sudah ada")
    p = KpiPeriod(
        year=payload.year,
        name=(payload.name or f"KPI {payload.year}").strip(),
        company_goal=payload.company_goal,
        submission_deadline=payload.submission_deadline,
    )
    db.add(p)
    db.commit()
    db.refresh(p)
    return _period_out(p)


def update_period(db: Session, ctx: Ctx, period_id: UUID, payload: PeriodUpdate) -> PeriodOut:
    if not ctx.is_admin:
        raise _forbidden("Hanya admin/management yang bisa mengubah periode KPI")
    p = _period(db, period_id)
    data = payload.model_dump(exclude_unset=True)
    for key, value in data.items():
        if key in ("name", "is_closed") and value is None:
            continue  # kolom wajib: None berarti "tidak diubah"
        if key == "name":
            value = value.strip() or p.name
        setattr(p, key, value)
    db.commit()
    db.refresh(p)
    return _period_out(p)


# ---------------------------------------------------------------- sasaran & KPI


def _log(
    db: Session,
    ctx: Ctx,
    period_id: UUID,
    action: str,
    *,
    objective_id: UUID | None = None,
    item_id: UUID | None = None,
    detail: str | None = None,
) -> None:
    db.add(
        KpiActivity(
            period_id=period_id,
            objective_id=objective_id,
            item_id=item_id,
            actor_id=ctx.user.id,
            action=action,
            detail=detail,
        )
    )


def _objective(db: Session, objective_id: UUID) -> KpiObjective:
    o = db.get(KpiObjective, objective_id)
    if o is None:
        raise _not_found("Sasaran")
    return o


def _items(db: Session, objective_ids: list[UUID]) -> list[KpiItem]:
    if not objective_ids:
        return []
    return list(
        db.execute(
            select(KpiItem)
            .where(KpiItem.objective_id.in_(objective_ids))
            .order_by(KpiItem.sort_order, KpiItem.created_at)
        ).scalars()
    )


def _checkins(db: Session, item_ids: list[UUID]) -> dict[UUID, dict[int, KpiCheckin]]:
    out: dict[UUID, dict[int, KpiCheckin]] = defaultdict(dict)
    if not item_ids:
        return out
    for c in db.execute(select(KpiCheckin).where(KpiCheckin.item_id.in_(item_ids))).scalars():
        out[c.item_id][c.month] = c
    return out


def _can_edit(ctx: Ctx, o: KpiObjective, period: KpiPeriod) -> bool:
    if period.is_closed or o.status not in EDITABLE:
        return False
    return ctx.is_admin or _is_head(ctx, o.department_id)


def _require_open(period: KpiPeriod) -> None:
    if period.is_closed:
        raise _bad("Periode KPI sudah ditutup")


def _require_edit(ctx: Ctx, o: KpiObjective, period: KpiPeriod) -> None:
    if period.is_closed:
        raise _bad("Periode KPI sudah ditutup")
    if o.status not in EDITABLE:
        raise _bad("KPI sedang direview atau sudah dikunci; tidak bisa diubah")
    if not (ctx.is_admin or _is_head(ctx, o.department_id)):
        raise _forbidden("Hanya head departemen ini yang bisa menyusun KPI-nya")


def create_objective(db: Session, ctx: Ctx, period_id: UUID, title: str, dept_id: UUID) -> UUID:
    period = _period(db, period_id)
    if period.is_closed:
        raise _bad("Periode KPI sudah ditutup")
    dept = db.get(KpiDepartment, dept_id)
    if dept is None or not dept.is_active:
        raise _not_found("Departemen")
    if not (ctx.is_admin or _is_head(ctx, dept_id)):
        raise _forbidden("Hanya head departemen ini yang bisa menyusun sasarannya")
    exists = db.execute(
        select(KpiObjective.id).where(
            KpiObjective.period_id == period_id, KpiObjective.department_id == dept_id
        )
    ).first()
    if exists:
        raise _bad("Departemen ini sudah punya sasaran di periode ini")
    o = KpiObjective(period_id=period_id, department_id=dept_id, title=title.strip())
    db.add(o)
    db.flush()
    _log(db, ctx, period_id, "created", objective_id=o.id, detail=o.title)
    db.commit()
    return o.id


def update_objective(db: Session, ctx: Ctx, objective_id: UUID, title: str) -> UUID:
    o = _objective(db, objective_id)
    _require_edit(ctx, o, _period(db, o.period_id))
    o.title = title.strip()
    db.commit()
    return o.id


def _apply_item(item: KpiItem, data: dict) -> None:
    for key, value in data.items():
        if key == "monthly_plan":
            item.monthly_plan = scoring.dump_monthly_plan(value)
        elif key in ("name", "unit") and isinstance(value, str):
            setattr(item, key, value.strip())
        elif key == "pic_label":
            item.pic_label = value.strip() if isinstance(value, str) and value.strip() else None
        else:
            setattr(item, key, value)


def add_item(db: Session, ctx: Ctx, objective_id: UUID, payload: ItemIn) -> UUID:
    o = _objective(db, objective_id)
    _require_edit(ctx, o, _period(db, o.period_id))
    if payload.pic_user_id:
        _validate_people(db, {payload.pic_user_id})
    count = len(_items(db, [o.id]))
    if count >= ctx.settings.max_kpis:
        raise _bad(f"Maksimal {ctx.settings.max_kpis} KPI per sasaran (lihat Pengaturan KPI)")
    item = KpiItem(objective_id=o.id)
    data = payload.model_dump()
    if not payload.sort_order:
        data["sort_order"] = count
    _apply_item(item, data)
    db.add(item)
    db.flush()
    if o.status == ObjectiveStatus.returned:
        _log(
            db, ctx, o.period_id, "item_added", objective_id=o.id, item_id=item.id, detail=item.name
        )
    db.commit()
    return item.id


def _item_with_objective(db: Session, item_id: UUID) -> tuple[KpiItem, KpiObjective]:
    item = db.get(KpiItem, item_id)
    if item is None:
        raise _not_found("KPI")
    return item, _objective(db, item.objective_id)


def update_item(db: Session, ctx: Ctx, item_id: UUID, payload: ItemUpdate) -> UUID:
    item, o = _item_with_objective(db, item_id)
    _require_edit(ctx, o, _period(db, o.period_id))
    data = payload.model_dump(exclude_unset=True)
    if data.get("pic_user_id"):
        _validate_people(db, {data["pic_user_id"]})
    _apply_item(item, data)
    # Berlaku juga untuk butir yang sudah disetujui: isinya bukan lagi yang
    # direview koordinator, jadi harus dilihat ulang.
    if (
        data
        and o.status == ObjectiveStatus.returned
        and item.review_status != ItemReviewStatus.pending
    ):
        item.review_status = ItemReviewStatus.pending
    db.commit()
    return o.id


def delete_item(db: Session, ctx: Ctx, item_id: UUID) -> UUID:
    item, o = _item_with_objective(db, item_id)
    _require_edit(ctx, o, _period(db, o.period_id))
    has_checkin = db.execute(select(KpiCheckin.id).where(KpiCheckin.item_id == item.id)).first()
    if has_checkin:
        raise _bad("KPI ini sudah punya check-in; ubah bobotnya jadi 0 alih-alih menghapus")
    db.execute(update(KpiActivity).where(KpiActivity.item_id == item.id).values(item_id=None))
    _log(db, ctx, o.period_id, "item_deleted", objective_id=o.id, detail=item.name)
    db.delete(item)
    db.commit()
    return o.id


def submission_checks(ctx: Ctx, o: KpiObjective, items: list[KpiItem]) -> list[CheckRow]:
    s = ctx.settings
    total = sum((Decimal(i.weight) for i in items), Decimal("0"))
    n = len(items)
    return [
        CheckRow(key="title", label="Sasaran departemen terisi", ok=bool(o.title.strip())),
        CheckRow(
            key="count",
            label=f"Jumlah KPI {s.min_kpis}–{s.max_kpis} (sekarang {n})",
            ok=s.min_kpis <= n <= s.max_kpis,
        ),
        CheckRow(
            key="weight",
            label=f"Total bobot 100% (sekarang {scoring_fmt(total)}%)",
            ok=total == Decimal("100"),
        ),
        CheckRow(
            key="pic",
            label="Setiap KPI punya PIC",
            ok=n > 0 and all(i.pic_user_id or (i.pic_label or "").strip() for i in items),
        ),
        CheckRow(
            key="target",
            label="Setiap KPI punya satuan dan target",
            ok=n > 0 and all((i.unit or "").strip() and i.target is not None for i in items),
        ),
    ]


def scoring_fmt(value: Decimal) -> str:
    text = f"{value.normalize():f}" if value == value.to_integral() else f"{value:.2f}"
    return text.replace(".", ",")


def _recipients_coordinator(db: Session, s: KpiSettings) -> list[UUID]:
    if s.coordinator_user_id:
        return [s.coordinator_user_id]
    return [u.id for u in _tenant_users(db).values() if u.is_active and u.role in ADMIN_ROLES]


def _recipients_directors(db: Session, s: KpiSettings) -> list[UUID]:
    dirs = _director_ids(s)
    if dirs:
        return dirs
    return [u.id for u in _tenant_users(db).values() if u.is_active and u.role in ADMIN_ROLES]


def _notify_many(db: Session, ids, ctx: Ctx, title: str, body: str, o: KpiObjective) -> None:
    for uid in dict.fromkeys(i for i in ids if i and i != ctx.user.id):
        notify(
            db,
            user_id=uid,
            title=title,
            body=body,
            category="kpi",
            entity_type="kpi_objective",
            entity_id=o.id,
        )


def submit(db: Session, ctx: Ctx, objective_id: UUID) -> UUID:
    o = _objective(db, objective_id)
    period = _period(db, o.period_id)
    _require_edit(ctx, o, period)
    items = _items(db, [o.id])
    failed = [c.label for c in submission_checks(ctx, o, items) if not c.ok]
    if failed:
        raise _bad("Belum bisa diajukan: " + "; ".join(failed))
    o.status = ObjectiveStatus.submitted
    o.submitted_by = ctx.user.id
    o.submitted_at = _now()
    o.return_note = None
    _log(db, ctx, o.period_id, "submitted", objective_id=o.id)
    db.commit()
    dept = db.get(KpiDepartment, o.department_id)
    _notify_many(
        db,
        _recipients_coordinator(db, ctx.settings),
        ctx,
        f"KPI {dept.name if dept else ''} diajukan untuk direview",
        f"{ctx.user.full_name} mengajukan sasaran dan {len(items)} KPI {period.name}.",
        o,
    )
    return o.id


def review(db: Session, ctx: Ctx, objective_id: UUID, payload: ReviewDecisionIn) -> UUID:
    o = _objective(db, objective_id)
    period = _period(db, o.period_id)
    if not ctx.is_coordinator:
        raise _forbidden("Hanya koordinator KPI yang mereview pengajuan")
    _require_open(period)
    if o.status != ObjectiveStatus.submitted:
        raise _bad("Sasaran ini tidak sedang menunggu review koordinator")
    items = {i.id: i for i in _items(db, [o.id])}
    for r in payload.items:
        item = items.get(r.item_id)
        if item is None:
            raise _bad("KPI yang direview bukan bagian dari sasaran ini")
        item.review_status = r.status
        item.review_note = (r.note or "").strip() or None
    note = (payload.note or "").strip() or None
    dept = db.get(KpiDepartment, o.department_id)
    if payload.decision == "approve":
        if any(i.review_status == ItemReviewStatus.revise for i in items.values()):
            raise _bad("Ada KPI yang ditandai perlu revisi; pilih Kembalikan ke head")
        for i in items.values():
            i.review_status = ItemReviewStatus.approved
        o.status = ObjectiveStatus.reviewed
        o.reviewed_by = ctx.user.id
        o.reviewed_at = _now()
        _log(db, ctx, o.period_id, "reviewed", objective_id=o.id, detail=note)
        db.commit()
        _notify_many(
            db,
            _recipients_directors(db, ctx.settings),
            ctx,
            f"KPI {dept.name if dept else ''} siap dikunci",
            f"{ctx.user.full_name} sudah mereview KPI {period.name}; menunggu kunci direksi.",
            o,
        )
    else:
        if not note and not any(i.review_status == ItemReviewStatus.revise for i in items.values()):
            raise _bad("Tulis catatan atau tandai KPI yang perlu diperbaiki")
        o.status = ObjectiveStatus.returned
        o.return_note = note
        _log(db, ctx, o.period_id, "returned", objective_id=o.id, detail=note)
        db.commit()
        _notify_many(
            db,
            [dept.head_user_id if dept else None, o.submitted_by],
            ctx,
            f"KPI {dept.name if dept else ''} dikembalikan untuk diperbaiki",
            note or "Lihat catatan per KPI di halaman Persetujuan.",
            o,
        )
    return o.id


def lock(db: Session, ctx: Ctx, objective_id: UUID) -> UUID:
    o = _objective(db, objective_id)
    period = _period(db, o.period_id)
    if not ctx.is_director:
        raise _forbidden("Hanya direksi yang mengunci KPI")
    _require_open(period)
    if o.status != ObjectiveStatus.reviewed:
        raise _bad("KPI baru bisa dikunci setelah direview koordinator")
    o.status = ObjectiveStatus.locked
    o.locked_by = ctx.user.id
    o.locked_at = _now()
    _log(db, ctx, o.period_id, "locked", objective_id=o.id)
    db.commit()
    dept = db.get(KpiDepartment, o.department_id)
    pics = [i.pic_user_id for i in _items(db, [o.id])]
    _notify_many(
        db,
        [dept.head_user_id if dept else None, *pics],
        ctx,
        f"KPI {dept.name if dept else ''} {period.name} sudah dikunci",
        "Target sudah final. Check-in bulanan dibuka di halaman KPI & Sasaran.",
        o,
    )
    return o.id


def director_return(db: Session, ctx: Ctx, objective_id: UUID, note: str | None) -> UUID:
    """Direksi mengembalikan (dari reviewed) atau membuka kunci (dari locked)."""
    o = _objective(db, objective_id)
    if not ctx.is_director:
        raise _forbidden("Hanya direksi yang bisa langkah ini")
    _require_open(_period(db, o.period_id))
    note = (note or "").strip()
    if not note:
        raise _bad("Tulis alasan supaya head tahu apa yang perlu diubah")
    if o.status == ObjectiveStatus.locked:
        action = "unlocked"
    elif o.status in (ObjectiveStatus.reviewed, ObjectiveStatus.submitted):
        action = "returned"
    else:
        raise _bad("Sasaran ini tidak sedang menunggu direksi atau terkunci")
    o.status = ObjectiveStatus.returned
    o.return_note = note
    _log(db, ctx, o.period_id, action, objective_id=o.id, detail=note)
    db.commit()
    dept = db.get(KpiDepartment, o.department_id)
    _notify_many(
        db,
        [dept.head_user_id if dept else None],
        ctx,
        f"KPI {dept.name if dept else ''} dibuka untuk diubah",
        note,
        o,
    )
    return o.id


# ---------------------------------------------------------------- check-in


def deadline_for(year: int, month: int, day: int) -> date:
    """Batas check-in bulan `month` = tanggal `day` bulan berikutnya."""
    if month == 12:
        return date(year + 1, 1, day)
    return date(year, month + 1, day)


def _can_checkin(ctx: Ctx, o: KpiObjective, item: KpiItem, period: KpiPeriod) -> bool:
    if period.is_closed or o.status != ObjectiveStatus.locked:
        return False
    return (
        ctx.is_admin
        or ctx.is_coordinator
        or _is_head(ctx, o.department_id)
        or (item.pic_user_id is not None and item.pic_user_id == ctx.user.id)
    )


def upsert_checkin(db: Session, ctx: Ctx, item_id: UUID, month: int, payload: CheckinIn) -> UUID:
    item, o = _item_with_objective(db, item_id)
    period = _period(db, o.period_id)
    if not 1 <= month <= 12:
        raise _bad("Bulan harus 1-12")
    if o.status != ObjectiveStatus.locked:
        raise _bad("Check-in dibuka setelah KPI dikunci direksi")
    if not _can_checkin(ctx, o, item, period):
        raise _forbidden("Hanya PIC, head departemen, atau koordinator yang bisa check-in KPI ini")
    if date(period.year, month, 1) > today():
        raise _bad("Bulan ini belum berjalan")
    th = thresholds(ctx.settings)
    plan = scoring.plan_for_month(
        Decimal(item.target), item.aggregation, scoring.parse_monthly_plan(item.monthly_plan), month
    )
    ratio = scoring.achievement(plan, payload.actual_value, item.direction)
    note = (payload.note or "").strip() or None
    if scoring.kpi_band(ratio, th) == "red" and not note:
        raise _bad("Status merah: tulis penyebab dan rencana perbaikan di catatan")
    existing = db.execute(
        select(KpiCheckin).where(KpiCheckin.item_id == item.id, KpiCheckin.month == month)
    ).scalar_one_or_none()
    late = today() > deadline_for(period.year, month, ctx.settings.checkin_deadline_day)
    if existing is None:
        c = KpiCheckin(
            item_id=item.id,
            month=month,
            plan_value=plan,
            actual_value=payload.actual_value,
            note=note,
            evidence_url=payload.evidence_url,
            is_late=late,
            submitted_by=ctx.user.id,
        )
        db.add(c)
        action, detail = "checkin", None
    else:
        old = existing.actual_value
        existing.plan_value = plan
        existing.actual_value = payload.actual_value
        existing.note = note
        existing.evidence_url = payload.evidence_url
        existing.updated_at = _now()
        existing.submitted_by = ctx.user.id
        action = "checkin_updated"
        detail = f"{scoring_fmt(Decimal(old))} → {scoring_fmt(payload.actual_value)}"
    _log(
        db,
        ctx,
        o.period_id,
        action,
        objective_id=o.id,
        item_id=item.id,
        detail=f"Bulan {month}" + (f" · {detail}" if detail else ""),
    )
    db.commit()
    return o.id


# ---------------------------------------------------------------- perhitungan


@dataclass
class ItemCalc:
    item: KpiItem
    plans: list[Decimal]
    checkins: dict[int, KpiCheckin]
    monthly_ratio: dict[int, Decimal]

    def agg(self, months: tuple[int, ...] | None = None) -> scoring.Aggregate | None:
        rows = [
            (m, Decimal(c.plan_value), Decimal(c.actual_value))
            for m, c in self.checkins.items()
            if months is None or m in months
        ]
        return scoring.aggregate(rows, self.item.aggregation, self.item.direction)


def _calc(item: KpiItem, checkins: dict[int, KpiCheckin]) -> ItemCalc:
    monthly = scoring.parse_monthly_plan(item.monthly_plan)
    plans = [
        scoring.plan_for_month(Decimal(item.target), item.aggregation, monthly, m)
        for m in range(1, 13)
    ]
    ratios = {
        m: scoring.achievement(Decimal(c.plan_value), Decimal(c.actual_value), item.direction)
        for m, c in checkins.items()
    }
    return ItemCalc(item=item, plans=plans, checkins=checkins, monthly_ratio=ratios)


def _dept_monthly(calcs: list[ItemCalc], th: scoring.Thresholds) -> list[Decimal | None]:
    out: list[Decimal | None] = []
    for m in range(1, 13):
        res = scoring.dept_score(
            ((Decimal(c.item.weight), c.monthly_ratio.get(m)) for c in calcs), th
        )
        out.append(res.score)
    return out


def _dept_over(
    calcs: list[ItemCalc], th: scoring.Thresholds, months: tuple[int, ...] | None
) -> scoring.DeptScore:
    pairs = []
    for c in calcs:
        a = c.agg(months)
        pairs.append((Decimal(c.item.weight), a.ratio if a else None))
    return scoring.dept_score(pairs, th)


def _activities(
    db: Session,
    period_id: UUID,
    objective_ids: list[UUID] | None,
    limit: int,
    dept_names: dict[UUID, str] | None = None,
    obj_dept: dict[UUID, UUID] | None = None,
) -> list[ActivityOut]:
    stmt = select(KpiActivity).where(KpiActivity.period_id == period_id)
    if objective_ids is not None:
        if not objective_ids:
            return []
        stmt = stmt.where(KpiActivity.objective_id.in_(objective_ids))
    rows = list(db.execute(stmt.order_by(KpiActivity.created_at.desc()).limit(limit)).scalars())
    users = _tenant_users(db, {r.actor_id for r in rows if r.actor_id})
    item_ids = {r.item_id for r in rows if r.item_id}
    items = (
        {
            i.id: i.name
            for i in db.execute(select(KpiItem).where(KpiItem.id.in_(item_ids))).scalars()
        }
        if item_ids
        else {}
    )
    out = []
    for r in rows:
        dept_name = None
        if dept_names and obj_dept and r.objective_id in obj_dept:
            dept_name = dept_names.get(obj_dept[r.objective_id])
        out.append(
            ActivityOut(
                id=r.id,
                action=r.action,
                detail=r.detail,
                actor_name=_name(users, r.actor_id),
                item_name=items.get(r.item_id) if r.item_id else None,
                department_name=dept_name,
                created_at=r.created_at,
            )
        )
    return out


def _checkin_out(c: KpiCheckin, item: KpiItem, users, th) -> CheckinOut:
    ratio = scoring.achievement(Decimal(c.plan_value), Decimal(c.actual_value), item.direction)
    return CheckinOut(
        month=c.month,
        plan_value=c.plan_value,
        actual_value=c.actual_value,
        ratio=ratio.quantize(Decimal("0.0001")),
        band=scoring.kpi_band(ratio, th),
        note=c.note,
        evidence_url=c.evidence_url,
        is_late=c.is_late,
        submitted_by_name=_name(users, c.submitted_by),
        submitted_at=c.submitted_at,
        updated_at=c.updated_at,
    )


def get_objective(db: Session, ctx: Ctx, objective_id: UUID) -> ObjectiveOut:
    o = _objective(db, objective_id)
    _ensure_visible(db, ctx, o.department_id)
    period = _period(db, o.period_id)
    dept = db.get(KpiDepartment, o.department_id)
    items = _items(db, [o.id])
    checkins = _checkins(db, [i.id for i in items])
    calcs = [_calc(i, checkins.get(i.id, {})) for i in items]
    th = thresholds(ctx.settings)
    user_ids = {
        o.submitted_by,
        o.reviewed_by,
        o.locked_by,
        dept.head_user_id if dept else None,
        *(i.pic_user_id for i in items),
        *(c.submitted_by for cs in checkins.values() for c in cs.values()),
    }
    users = _tenant_users(db, {u for u in user_ids if u})
    item_outs = []
    for c in calcs:
        a = c.agg()
        i = c.item
        item_outs.append(
            ItemOut(
                id=i.id,
                objective_id=i.objective_id,
                name=i.name,
                how_measured=i.how_measured,
                unit=i.unit,
                direction=i.direction,
                aggregation=i.aggregation,
                weight=i.weight,
                target=i.target,
                monthly_plan=scoring.parse_monthly_plan(i.monthly_plan),
                plans=c.plans,
                pic_user_id=i.pic_user_id,
                pic_label=i.pic_label,
                pic_name=_name(users, i.pic_user_id),
                sort_order=i.sort_order,
                review_status=i.review_status,
                review_note=i.review_note,
                checkins=[_checkin_out(ch, i, users, th) for _, ch in sorted(c.checkins.items())],
                ytd_ratio=a.ratio.quantize(Decimal("0.0001")) if a else None,
                ytd_band=scoring.kpi_band(a.ratio, th) if a else None,
                ytd_actual=a.actual if a else None,
                ytd_plan=a.plan if a else None,
                can_checkin=_can_checkin(ctx, o, i, period),
            )
        )
    ytd = _dept_over(calcs, th, None)
    total = sum((Decimal(i.weight) for i in items), Decimal("0"))
    can_edit = _can_edit(ctx, o, period)
    return ObjectiveOut(
        id=o.id,
        period_id=o.period_id,
        department_id=o.department_id,
        department_name=dept.name if dept else "-",
        head_user_id=dept.head_user_id if dept else None,
        head_name=_name(users, dept.head_user_id) if dept else None,
        title=o.title,
        status=o.status,
        return_note=o.return_note,
        submitted_at=o.submitted_at,
        submitted_by_name=_name(users, o.submitted_by),
        reviewed_at=o.reviewed_at,
        reviewed_by_name=_name(users, o.reviewed_by),
        locked_at=o.locked_at,
        locked_by_name=_name(users, o.locked_by),
        total_weight=total,
        items=item_outs,
        checks=submission_checks(ctx, o, items),
        can_edit=can_edit,
        can_submit=can_edit,
        can_review=ctx.is_coordinator and o.status == ObjectiveStatus.submitted,
        can_lock=ctx.is_director and o.status == ObjectiveStatus.reviewed,
        can_unlock=ctx.is_director
        and o.status in (ObjectiveStatus.locked, ObjectiveStatus.reviewed),
        monthly_scores=_dept_monthly(calcs, th),
        ytd_score=ytd.score,
        ytd_band=scoring.dept_band(ytd.score, th),
        ytd_coverage=ytd.coverage,
        activities=_activities(db, o.period_id, [o.id], 30),
    )


def _last_due_month(period: KpiPeriod, day: int) -> int:
    """Bulan terakhir yang batas check-in-nya sudah lewat (0 = belum ada)."""
    t = today()
    last = 0
    for m in range(1, 13):
        if deadline_for(period.year, m, day) < t:
            last = m
    return last


def board(db: Session, ctx: Ctx, period_id: UUID) -> BoardOut:
    period = _period(db, period_id)
    th = thresholds(ctx.settings)
    visible = _visible_dept_ids(db, ctx, period_id)
    depts = [d for d in _departments(db) if visible is None or d.id in visible]
    objectives = list(
        db.execute(select(KpiObjective).where(KpiObjective.period_id == period_id)).scalars()
    )
    by_dept = {o.department_id: o for o in objectives}
    # Departemen nonaktif tetap muncul bila sudah punya sasaran di periode ini.
    depts = [d for d in depts if d.is_active or d.id in by_dept]
    shown_objs = [by_dept[d.id] for d in depts if d.id in by_dept]
    items = _items(db, [o.id for o in shown_objs])
    checkins = _checkins(db, [i.id for i in items])
    calcs_by_obj: dict[UUID, list[ItemCalc]] = defaultdict(list)
    for i in items:
        calcs_by_obj[i.objective_id].append(_calc(i, checkins.get(i.id, {})))
    users = _tenant_users(
        db,
        {d.head_user_id for d in depts if d.head_user_id}
        | {i.pic_user_id for i in items if i.pic_user_id},
    )
    last_due = _last_due_month(period, ctx.settings.checkin_deadline_day)
    company_counts = {"green": 0, "yellow": 0, "red": 0, "none": 0}
    dept_rows: list[BoardDeptOut] = []
    red_items: list[BoardItemOut] = []
    ytd_scores: list[Decimal] = []
    monthly_matrix: list[list[Decimal | None]] = []
    for d in depts:
        o = by_dept.get(d.id)
        calcs = calcs_by_obj.get(o.id, []) if o else []
        counts = {"green": 0, "yellow": 0, "red": 0, "none": 0}
        missing = 0
        for c in calcs:
            a = c.agg()
            band = scoring.kpi_band(a.ratio, th) if a else None
            counts[band or "none"] += 1
            company_counts[band or "none"] += 1
            if o and o.status == ObjectiveStatus.locked:
                missing += sum(1 for m in range(1, last_due + 1) if m not in c.checkins)
            if c.checkins:
                last_m = max(c.checkins)
                ratio = c.monthly_ratio[last_m]
                if scoring.kpi_band(ratio, th) == "red":
                    red_items.append(
                        BoardItemOut(
                            item_id=c.item.id,
                            name=c.item.name,
                            department_name=d.name,
                            pic_name=_name(users, c.item.pic_user_id) or c.item.pic_label,
                            ratio=ratio.quantize(Decimal("0.0001")),
                            band="red",
                            month=last_m,
                            note=c.checkins[last_m].note,
                        )
                    )
        ytd = _dept_over(calcs, th, None)
        monthly = _dept_monthly(calcs, th)
        if ytd.score is not None:
            ytd_scores.append(ytd.score)
        monthly_matrix.append(monthly)
        dept_rows.append(
            BoardDeptOut(
                department_id=d.id,
                department_name=d.name,
                head_user_id=d.head_user_id,
                head_name=_name(users, d.head_user_id),
                objective_id=o.id if o else None,
                objective_title=o.title if o else None,
                status=o.status if o else None,
                kpi_count=len(calcs),
                total_weight=sum((Decimal(c.item.weight) for c in calcs), Decimal("0")),
                monthly_scores=monthly,
                ytd_score=ytd.score,
                ytd_band=scoring.dept_band(ytd.score, th),
                ytd_coverage=ytd.coverage,
                band_counts=counts,
                missing_checkins=missing,
                is_mine=_is_head(ctx, d.id)
                or any(c.item.pic_user_id == ctx.user.id for c in calcs),
            )
        )
    company = (
        (sum(ytd_scores, Decimal("0")) / Decimal(len(ytd_scores))).quantize(Decimal("0.1"))
        if ytd_scores
        else None
    )
    company_monthly: list[Decimal | None] = []
    for m in range(12):
        vals = [v for row in monthly_matrix if (v := row[m]) is not None]
        company_monthly.append(
            (sum(vals, Decimal("0")) / Decimal(len(vals))).quantize(Decimal("0.1"))
            if vals
            else None
        )
    t = today()
    current_deadline = None
    if t.year == period.year and t.month > 1:
        current_deadline = deadline_for(period.year, t.month - 1, ctx.settings.checkin_deadline_day)
    elif t.year == period.year + 1 and t.month == 1:
        current_deadline = deadline_for(period.year, 12, ctx.settings.checkin_deadline_day)
    red_items.sort(key=lambda r: r.ratio or Decimal("0"))
    obj_dept = {o.id: o.department_id for o in shown_objs}
    return BoardOut(
        period=_period_out(period),
        company_score=company,
        company_band=scoring.dept_band(company, th),
        company_monthly=company_monthly,
        band_counts=company_counts,
        last_month=last_due,
        checkin_deadline=current_deadline,
        departments=dept_rows,
        red_items=red_items[:20],
        activities=_activities(
            db,
            period_id,
            None if visible is None else list(obj_dept),
            15,
            dept_names={d.id: d.name for d in depts},
            obj_dept=obj_dept,
        ),
    )


# ---------------------------------------------------------------- review kuartal


def _review_row(db: Session, period_id: UUID, dept_id: UUID, quarter: int) -> KpiReview | None:
    return db.execute(
        select(KpiReview).where(
            KpiReview.period_id == period_id,
            KpiReview.department_id == dept_id,
            KpiReview.quarter == quarter,
        )
    ).scalar_one_or_none()


def _quarter_score(calcs: list[ItemCalc], th: scoring.Thresholds, quarter: int):
    return _dept_over(calcs, th, scoring.QUARTER_MONTHS[quarter])


def list_reviews(db: Session, ctx: Ctx, period_id: UUID, quarter: int) -> list[ReviewOut]:
    if quarter not in scoring.QUARTER_MONTHS:
        raise _bad("Kuartal harus 1-4")
    period = _period(db, period_id)
    th = thresholds(ctx.settings)
    visible = _visible_dept_ids(db, ctx, period_id)
    objectives = {
        o.department_id: o
        for o in db.execute(
            select(KpiObjective).where(KpiObjective.period_id == period_id)
        ).scalars()
    }
    depts = [
        d for d in _departments(db) if (visible is None or d.id in visible) and d.id in objectives
    ]
    items = _items(db, [objectives[d.id].id for d in depts])
    checkins = _checkins(db, [i.id for i in items])
    calcs_by_obj: dict[UUID, list[ItemCalc]] = defaultdict(list)
    for i in items:
        calcs_by_obj[i.objective_id].append(_calc(i, checkins.get(i.id, {})))
    reviews = {
        (r.department_id, r.quarter): r
        for r in db.execute(select(KpiReview).where(KpiReview.period_id == period_id)).scalars()
    }
    users = _tenant_users(
        db,
        {d.head_user_id for d in depts if d.head_user_id}
        | {r.approved_by for r in reviews.values() if r.approved_by},
    )
    months = scoring.QUARTER_MONTHS[quarter]
    cap = Decimal(ctx.settings.max_achievement_pct) / Decimal("100")
    out = []
    for d in depts:
        o = objectives[d.id]
        calcs = calcs_by_obj.get(o.id, [])
        live = _quarter_score(calcs, th, quarter)
        r = reviews.get((d.id, quarter))
        prev = None
        if quarter > 1:
            pr = reviews.get((d.id, quarter - 1))
            prev = (
                Decimal(pr.approved_score).quantize(Decimal("0.1"))
                if pr is not None and pr.approved_score is not None
                else _quarter_score(calcs, th, quarter - 1).score
            )
        rows = []
        for c in calcs:
            a = c.agg(months)
            capped = min(a.ratio, cap) if a else None
            rows.append(
                ReviewItemRow(
                    item_id=c.item.id,
                    name=c.item.name,
                    unit=c.item.unit,
                    direction=c.item.direction,
                    weight=c.item.weight,
                    plan=a.plan if a else None,
                    actual=a.actual if a else None,
                    ratio=a.ratio.quantize(Decimal("0.0001")) if a else None,
                    capped=capped.quantize(Decimal("0.0001")) if capped is not None else None,
                    band=scoring.kpi_band(a.ratio, th) if a else None,
                    score=(Decimal(c.item.weight) * capped).quantize(Decimal("0.1"))
                    if capped is not None
                    else None,
                )
            )
        approved = r is not None and r.status == ReviewStatus.approved
        score = live.score
        if approved and r is not None and r.approved_score is not None:
            score = Decimal(r.approved_score).quantize(Decimal("0.1"))
        actions = []
        if r is not None:
            actions = [
                ReviewActionOut(
                    id=a.id,
                    title=a.title,
                    pic_label=a.pic_label,
                    due_date=a.due_date,
                    is_done=a.is_done,
                )
                for a in db.execute(
                    select(KpiReviewAction)
                    .where(KpiReviewAction.review_id == r.id)
                    .order_by(KpiReviewAction.created_at)
                ).scalars()
            ]
        can_edit = (
            (not approved)
            and not period.is_closed
            and (ctx.is_coordinator or ctx.is_admin or _is_head(ctx, d.id))
        )
        out.append(
            ReviewOut(
                review_id=r.id if r else None,
                department_id=d.id,
                department_name=d.name,
                head_name=_name(users, d.head_user_id),
                objective_title=o.title,
                quarter=quarter,
                live_score=live.score,
                score=score,
                band=scoring.dept_band(score, th),
                coverage=live.coverage,
                previous_score=prev,
                status=r.status if r else ReviewStatus.draft,
                went_well=r.went_well if r else None,
                obstacles=r.obstacles if r else None,
                decisions=r.decisions if r else None,
                approved_by_name=_name(users, r.approved_by) if r else None,
                approved_at=r.approved_at if r else None,
                rows=rows,
                actions=actions,
                can_edit=can_edit,
                can_approve=ctx.is_director and not approved and live.score is not None,
            )
        )
    return out


def _get_or_create_review(db: Session, period_id: UUID, dept_id: UUID, quarter: int) -> KpiReview:
    if quarter not in scoring.QUARTER_MONTHS:
        raise _bad("Kuartal harus 1-4")
    r = _review_row(db, period_id, dept_id, quarter)
    if r is None:
        has_obj = db.execute(
            select(KpiObjective.id).where(
                KpiObjective.period_id == period_id, KpiObjective.department_id == dept_id
            )
        ).first()
        if not has_obj:
            raise _not_found("Sasaran departemen di periode ini")
        r = KpiReview(period_id=period_id, department_id=dept_id, quarter=quarter)
        db.add(r)
        db.flush()
    return r


def _require_review_edit(ctx: Ctx, r: KpiReview, period: KpiPeriod) -> None:
    if period.is_closed:
        raise _bad("Periode KPI sudah ditutup")
    if r.status == ReviewStatus.approved:
        raise _bad("Review kuartal ini sudah disetujui direksi")
    if not (ctx.is_coordinator or ctx.is_admin or _is_head(ctx, r.department_id)):
        raise _forbidden("Hanya koordinator, admin, atau head departemen yang mengisi review")


def save_review_notes(
    db: Session, ctx: Ctx, period_id: UUID, dept_id: UUID, quarter: int, payload: ReviewNotesIn
) -> None:
    period = _period(db, period_id)
    r = _get_or_create_review(db, period_id, dept_id, quarter)
    _require_review_edit(ctx, r, period)
    r.went_well = payload.went_well
    r.obstacles = payload.obstacles
    r.decisions = payload.decisions
    r.updated_at = _now()
    db.commit()


def approve_review(db: Session, ctx: Ctx, period_id: UUID, dept_id: UUID, quarter: int) -> None:
    if not ctx.is_director:
        raise _forbidden("Hanya direksi yang menyetujui skor kuartal")
    period = _period(db, period_id)
    _require_open(period)
    r = _get_or_create_review(db, period_id, dept_id, quarter)
    if r.status == ReviewStatus.approved:
        raise _bad("Skor kuartal ini sudah disetujui")
    rows = [x for x in list_reviews(db, ctx, period_id, quarter) if x.department_id == dept_id]
    if not rows or rows[0].live_score is None:
        raise _bad("Belum ada check-in di kuartal ini; skor belum bisa disetujui")
    r.status = ReviewStatus.approved
    r.approved_score = rows[0].live_score
    r.approved_by = ctx.user.id
    r.approved_at = _now()
    o = db.execute(
        select(KpiObjective).where(
            KpiObjective.period_id == period_id, KpiObjective.department_id == dept_id
        )
    ).scalar_one()
    _log(
        db,
        ctx,
        period.id,
        "review_approved",
        objective_id=o.id,
        detail=f"Q{quarter} · skor {scoring_fmt(Decimal(r.approved_score))}",
    )
    db.commit()
    dept = db.get(KpiDepartment, dept_id)
    _notify_many(
        db,
        [dept.head_user_id if dept else None],
        ctx,
        f"Skor Q{quarter} {dept.name if dept else ''} disetujui",
        f"Skor resmi Q{quarter}: {scoring_fmt(Decimal(r.approved_score))}.",
        o,
    )


def add_action(
    db: Session, ctx: Ctx, period_id: UUID, dept_id: UUID, quarter: int, payload: ReviewActionIn
) -> None:
    period = _period(db, period_id)
    r = _get_or_create_review(db, period_id, dept_id, quarter)
    _require_review_edit(ctx, r, period)
    db.add(
        KpiReviewAction(
            review_id=r.id,
            title=payload.title.strip(),
            pic_label=(payload.pic_label or "").strip() or None,
            due_date=payload.due_date,
            is_done=payload.is_done,
        )
    )
    db.commit()


def _action(db: Session, action_id: UUID) -> tuple[KpiReviewAction, KpiReview]:
    a = db.get(KpiReviewAction, action_id)
    if a is None:
        raise _not_found("Tindak lanjut")
    r = db.get(KpiReview, a.review_id)
    if r is None:
        raise _not_found("Review")
    return a, r


def update_action(db: Session, ctx: Ctx, action_id: UUID, payload: ReviewActionUpdate) -> None:
    a, r = _action(db, action_id)
    period = _period(db, r.period_id)
    allowed = ctx.is_coordinator or ctx.is_admin or _is_head(ctx, r.department_id)
    if not allowed:
        raise _forbidden(
            "Hanya koordinator, admin, atau head departemen yang mengubah tindak lanjut"
        )
    data = payload.model_dump(exclude_unset=True)
    # Setelah skor disetujui, tindak lanjut tetap boleh dicentang selesai
    # (dipantau sampai review berikutnya) tapi isinya tidak diubah lagi.
    if r.status == ReviewStatus.approved and set(data) - {"is_done"}:
        raise _bad("Review sudah disetujui; hanya status selesai yang bisa diubah")
    if period.is_closed:
        raise _bad("Periode KPI sudah ditutup")
    for key, value in data.items():
        if key in ("title", "pic_label") and isinstance(value, str):
            value = value.strip() or (None if key == "pic_label" else a.title)
        setattr(a, key, value)
    db.commit()


def delete_action(db: Session, ctx: Ctx, action_id: UUID) -> None:
    a, r = _action(db, action_id)
    _require_review_edit(ctx, r, _period(db, r.period_id))
    db.delete(a)
    db.commit()
