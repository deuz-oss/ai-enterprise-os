"""Router KPI & Sasaran. Terbuka untuk semua staf internal tenant (bukan
karyawan outsourcing); hak per langkah diatur di `service` lewat peran KPI
(admin, koordinator, direksi, head, PIC)."""

from __future__ import annotations

from uuid import UUID

from app.core.database import get_db
from app.core.security import get_current_user, require_tenant_user
from app.modules.kpi import service
from app.modules.kpi.schemas import (
    BoardOut,
    CheckinIn,
    DepartmentIn,
    DepartmentOut,
    ItemIn,
    ItemUpdate,
    KpiMeOut,
    KpiSettingsIn,
    KpiSettingsOut,
    NoteIn,
    ObjectiveIn,
    ObjectiveOut,
    ObjectiveUpdate,
    PeriodIn,
    PeriodOut,
    PeriodUpdate,
    PersonOut,
    ReviewActionIn,
    ReviewActionUpdate,
    ReviewDecisionIn,
    ReviewNotesIn,
    ReviewOut,
)
from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

router = APIRouter(
    prefix="/kpi",
    tags=["kpi"],
    dependencies=[Depends(get_current_user), Depends(require_tenant_user())],
)


def get_ctx(db: Session = Depends(get_db), user=Depends(get_current_user)) -> service.Ctx:
    return service.context(db, user)


# ------------------------------------------------------------ peran & pengaturan


@router.get("/me", response_model=KpiMeOut)
def me(db: Session = Depends(get_db), ctx: service.Ctx = Depends(get_ctx)):
    return service.me(db, ctx)


@router.get("/settings", response_model=KpiSettingsOut)
def get_settings(db: Session = Depends(get_db), ctx: service.Ctx = Depends(get_ctx)):
    return service.settings_out(db, ctx.settings)


@router.put("/settings", response_model=KpiSettingsOut)
def put_settings(
    payload: KpiSettingsIn, db: Session = Depends(get_db), ctx: service.Ctx = Depends(get_ctx)
):
    return service.update_settings(db, ctx, payload)


@router.get("/people", response_model=list[PersonOut])
def people(db: Session = Depends(get_db), ctx: service.Ctx = Depends(get_ctx)):
    return service.people(db)


# ------------------------------------------------------------ departemen


@router.get("/departments", response_model=list[DepartmentOut])
def list_departments(db: Session = Depends(get_db), ctx: service.Ctx = Depends(get_ctx)):
    return service.list_departments(db, ctx)


@router.post("/departments", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentIn, db: Session = Depends(get_db), ctx: service.Ctx = Depends(get_ctx)
):
    return service.create_department(db, ctx, payload)


@router.post("/departments/defaults", response_model=list[DepartmentOut])
def seed_departments(db: Session = Depends(get_db), ctx: service.Ctx = Depends(get_ctx)):
    return service.seed_default_departments(db, ctx)


@router.put("/departments/{dept_id}", response_model=DepartmentOut)
def update_department(
    dept_id: UUID,
    payload: DepartmentIn,
    db: Session = Depends(get_db),
    ctx: service.Ctx = Depends(get_ctx),
):
    return service.update_department(db, ctx, dept_id, payload)


@router.delete("/departments/{dept_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_department(
    dept_id: UUID, db: Session = Depends(get_db), ctx: service.Ctx = Depends(get_ctx)
):
    service.delete_department(db, ctx, dept_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ------------------------------------------------------------ periode & papan


@router.get("/periods", response_model=list[PeriodOut])
def list_periods(db: Session = Depends(get_db), ctx: service.Ctx = Depends(get_ctx)):
    return service.list_periods(db)


@router.post("/periods", response_model=PeriodOut, status_code=status.HTTP_201_CREATED)
def create_period(
    payload: PeriodIn, db: Session = Depends(get_db), ctx: service.Ctx = Depends(get_ctx)
):
    return service.create_period(db, ctx, payload)


@router.patch("/periods/{period_id}", response_model=PeriodOut)
def update_period(
    period_id: UUID,
    payload: PeriodUpdate,
    db: Session = Depends(get_db),
    ctx: service.Ctx = Depends(get_ctx),
):
    return service.update_period(db, ctx, period_id, payload)


@router.get("/periods/{period_id}/board", response_model=BoardOut)
def board(period_id: UUID, db: Session = Depends(get_db), ctx: service.Ctx = Depends(get_ctx)):
    return service.board(db, ctx, period_id)


# ------------------------------------------------------------ sasaran & KPI


@router.post(
    "/periods/{period_id}/objectives",
    response_model=ObjectiveOut,
    status_code=status.HTTP_201_CREATED,
)
def create_objective(
    period_id: UUID,
    payload: ObjectiveIn,
    db: Session = Depends(get_db),
    ctx: service.Ctx = Depends(get_ctx),
):
    oid = service.create_objective(db, ctx, period_id, payload.title, payload.department_id)
    return service.get_objective(db, ctx, oid)


@router.get("/objectives/{objective_id}", response_model=ObjectiveOut)
def get_objective(
    objective_id: UUID, db: Session = Depends(get_db), ctx: service.Ctx = Depends(get_ctx)
):
    return service.get_objective(db, ctx, objective_id)


@router.patch("/objectives/{objective_id}", response_model=ObjectiveOut)
def update_objective(
    objective_id: UUID,
    payload: ObjectiveUpdate,
    db: Session = Depends(get_db),
    ctx: service.Ctx = Depends(get_ctx),
):
    service.update_objective(db, ctx, objective_id, payload.title)
    return service.get_objective(db, ctx, objective_id)


@router.post(
    "/objectives/{objective_id}/items",
    response_model=ObjectiveOut,
    status_code=status.HTTP_201_CREATED,
)
def add_item(
    objective_id: UUID,
    payload: ItemIn,
    db: Session = Depends(get_db),
    ctx: service.Ctx = Depends(get_ctx),
):
    service.add_item(db, ctx, objective_id, payload)
    return service.get_objective(db, ctx, objective_id)


@router.patch("/items/{item_id}", response_model=ObjectiveOut)
def update_item(
    item_id: UUID,
    payload: ItemUpdate,
    db: Session = Depends(get_db),
    ctx: service.Ctx = Depends(get_ctx),
):
    oid = service.update_item(db, ctx, item_id, payload)
    return service.get_objective(db, ctx, oid)


@router.delete("/items/{item_id}", response_model=ObjectiveOut)
def delete_item(item_id: UUID, db: Session = Depends(get_db), ctx: service.Ctx = Depends(get_ctx)):
    oid = service.delete_item(db, ctx, item_id)
    return service.get_objective(db, ctx, oid)


@router.post("/objectives/{objective_id}/submit", response_model=ObjectiveOut)
def submit(objective_id: UUID, db: Session = Depends(get_db), ctx: service.Ctx = Depends(get_ctx)):
    service.submit(db, ctx, objective_id)
    return service.get_objective(db, ctx, objective_id)


@router.post("/objectives/{objective_id}/review", response_model=ObjectiveOut)
def review(
    objective_id: UUID,
    payload: ReviewDecisionIn,
    db: Session = Depends(get_db),
    ctx: service.Ctx = Depends(get_ctx),
):
    service.review(db, ctx, objective_id, payload)
    return service.get_objective(db, ctx, objective_id)


@router.post("/objectives/{objective_id}/lock", response_model=ObjectiveOut)
def lock(objective_id: UUID, db: Session = Depends(get_db), ctx: service.Ctx = Depends(get_ctx)):
    service.lock(db, ctx, objective_id)
    return service.get_objective(db, ctx, objective_id)


@router.post("/objectives/{objective_id}/reopen", response_model=ObjectiveOut)
def reopen(
    objective_id: UUID,
    payload: NoteIn,
    db: Session = Depends(get_db),
    ctx: service.Ctx = Depends(get_ctx),
):
    service.director_return(db, ctx, objective_id, payload.note)
    return service.get_objective(db, ctx, objective_id)


# ------------------------------------------------------------ check-in


@router.put("/items/{item_id}/checkins/{month}", response_model=ObjectiveOut)
def checkin(
    item_id: UUID,
    month: int,
    payload: CheckinIn,
    db: Session = Depends(get_db),
    ctx: service.Ctx = Depends(get_ctx),
):
    oid = service.upsert_checkin(db, ctx, item_id, month, payload)
    return service.get_objective(db, ctx, oid)


# ------------------------------------------------------------ review kuartal


@router.get("/periods/{period_id}/reviews", response_model=list[ReviewOut])
def list_reviews(
    period_id: UUID,
    quarter: int = Query(1, ge=1, le=4),
    db: Session = Depends(get_db),
    ctx: service.Ctx = Depends(get_ctx),
):
    return service.list_reviews(db, ctx, period_id, quarter)


@router.put(
    "/periods/{period_id}/reviews/{dept_id}/{quarter}",
    status_code=status.HTTP_204_NO_CONTENT,
)
def save_review(
    period_id: UUID,
    dept_id: UUID,
    quarter: int,
    payload: ReviewNotesIn,
    db: Session = Depends(get_db),
    ctx: service.Ctx = Depends(get_ctx),
):
    service.save_review_notes(db, ctx, period_id, dept_id, quarter, payload)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/periods/{period_id}/reviews/{dept_id}/{quarter}/approve",
    status_code=status.HTTP_204_NO_CONTENT,
)
def approve_review(
    period_id: UUID,
    dept_id: UUID,
    quarter: int,
    db: Session = Depends(get_db),
    ctx: service.Ctx = Depends(get_ctx),
):
    service.approve_review(db, ctx, period_id, dept_id, quarter)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/periods/{period_id}/reviews/{dept_id}/{quarter}/actions",
    status_code=status.HTTP_204_NO_CONTENT,
)
def add_action(
    period_id: UUID,
    dept_id: UUID,
    quarter: int,
    payload: ReviewActionIn,
    db: Session = Depends(get_db),
    ctx: service.Ctx = Depends(get_ctx),
):
    service.add_action(db, ctx, period_id, dept_id, quarter, payload)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.patch("/review-actions/{action_id}", status_code=status.HTTP_204_NO_CONTENT)
def update_action(
    action_id: UUID,
    payload: ReviewActionUpdate,
    db: Session = Depends(get_db),
    ctx: service.Ctx = Depends(get_ctx),
):
    service.update_action(db, ctx, action_id, payload)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/review-actions/{action_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_action(
    action_id: UUID, db: Session = Depends(get_db), ctx: service.Ctx = Depends(get_ctx)
):
    service.delete_action(db, ctx, action_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
