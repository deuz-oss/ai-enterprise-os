from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.bootstrap import run_bootstrap
from app.core.config import get_settings
from app.core.database import Base, SessionLocal, engine
from app.core.db_errors import register_db_error_handlers
from app.core.security import require_active_subscription, require_roles
from app.core.storage import ensure_storage
from app.core.tenancy import TenantContextMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    if settings.app_env != "test":
        if settings.app_env == "production":
            # Skema dikelola Alembic (dijalankan entrypoint container).
            # create_all TIDAK dipanggil agar tidak mendahului migrasi.
            ensure_storage()
            with SessionLocal() as db:
                run_bootstrap(db)
        else:
            Base.metadata.create_all(bind=engine)
            ensure_storage()
            with SessionLocal() as db:
                run_bootstrap(db)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title=settings.project_name, version="0.2.0", lifespan=lifespan)
    register_db_error_handlers(app)

    # Konteks tenant harus terpasang sebelum dependency/endpoint dieksekusi.
    app.add_middleware(TenantContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        # Header kustom (bukan header "simple" bawaan CORS) harus di-expose
        # eksplisit atau browser diam-diam menyembunyikannya dari JS di
        # request cross-origin -- ketahuan saat X-Total-Count (Batch 1c,
        # pagination /candidates & /job-orders) selalu null di frontend
        # meski response header-nya benar (dicek via curl/proxy same-origin).
        # X-Error-Code: kode stabil billing (subscription_past_due,
        # subscription_required, metered_blocked) untuk banner gagal bayar.
        expose_headers=["X-Total-Count", "X-Has-More", "X-Error-Code", "Content-Disposition"],
    )

    from app.modules.accounting.router import router as accounting_router
    from app.modules.accounting.transactions_router import router as accounting_tx_router
    from app.modules.ai.router import (
        finance_router as ai_finance_router,
    )
    from app.modules.ai.router import (
        hr_router as ai_hr_router,
    )
    from app.modules.ai.router import (
        nav_router as ai_nav_router,
    )
    from app.modules.ai.router import (
        presales_router as ai_presales_router,
    )
    from app.modules.ai.router import (
        recruitment_router as ai_recruitment_router,
    )
    from app.modules.ai_interview.router import public_router as ai_interview_public_router
    from app.modules.ai_interview.router import router as ai_interview_router
    from app.modules.apps.router import router as apps_router
    from app.modules.attendance.router import router as attendance_router
    from app.modules.audit.router import router as audit_router
    from app.modules.auth.router import router as auth_router
    from app.modules.billing.router import account_router as billing_account_router
    from app.modules.billing.router import router as billing_router
    from app.modules.billing.router import sandbox_router as billing_sandbox_router
    from app.modules.billing.router import webhook_router as billing_webhook_router
    from app.modules.blacklist.router import router as blacklist_router
    from app.modules.bpjs.router import router as bpjs_router
    from app.modules.chat.router import ai_router as chat_ai_router
    from app.modules.chat.router import router as chat_router
    from app.modules.chat.router import ws_router as chat_ws_router
    from app.modules.clients.router import lookup_router as clients_lookup_router
    from app.modules.clients.router import public_router as clients_public_router
    from app.modules.clients.router import router as clients_router
    from app.modules.dashboard.router import router as dashboard_router
    from app.modules.esign.router import router as esign_router
    from app.modules.esign.router import webhook_router as esign_webhook_router
    from app.modules.ess.router import router as ess_router
    from app.modules.files import router as files_router
    from app.modules.finance.router import pr_router as payment_request_router
    from app.modules.finance.router import router as finance_router
    from app.modules.hrd.router import employees_view_router as hrd_employees_view_router
    from app.modules.hrd.router import onboarding_public_router
    from app.modules.hrd.router import router as hrd_router
    from app.modules.integrations.router import public_router as google_integration_public_router
    from app.modules.integrations.router import router as google_integration_router
    from app.modules.job_portal.router import router as job_portal_router
    from app.modules.kpi.router import router as kpi_router
    from app.modules.notifications.router import router as notifications_router
    from app.modules.pages import router as pages_router
    from app.modules.payroll.router import public_router as payroll_public_router
    from app.modules.payroll.router import router as payroll_router
    from app.modules.platform.router import router as platform_router
    from app.modules.presales.router import (
        agreement_templates_router as presales_agreement_templates_router,
    )
    from app.modules.presales.router import agreements_router as presales_agreements_router
    from app.modules.presales.router import companies_router as presales_companies_router
    from app.modules.presales.router import custom_fields_router as presales_custom_fields_router
    from app.modules.presales.router import (
        quotation_templates_router as presales_quotation_templates_router,
    )
    from app.modules.presales.router import quotations_router as presales_quotations_router
    from app.modules.presales.router import router as presales_router
    from app.modules.presales.router import (
        suppressed_contacts_router as presales_suppressed_contacts_router,
    )
    from app.modules.rates.router import router as rates_router
    from app.modules.recruitment.router import router as recruitment_router
    from app.modules.talentpool.router import branding_admin_router as talentpool_branding_router
    from app.modules.talentpool.router import router as talentpool_router

    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(audit_router, prefix="/api/v1")
    app.include_router(platform_router, prefix="/api/v1")
    # Guard langganan Opsi G (Fase 28): tanpa subscription aktif → 403.
    app.include_router(
        presales_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(
        presales_companies_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(
        presales_custom_fields_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(
        presales_suppressed_contacts_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(
        presales_quotation_templates_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(
        presales_quotations_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(
        presales_agreement_templates_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(
        presales_agreements_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    # Lookup dulu, baru router utama -- lihat komentar di clients/router.py.
    app.include_router(
        clients_lookup_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(
        clients_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(
        recruitment_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(
        kpi_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(
        blacklist_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(
        talentpool_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(
        talentpool_branding_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(
        ai_interview_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    # Sesi kandidat via invite_token: publik, tanpa guard lisensi/JWT (pola sama job_portal).
    app.include_router(ai_interview_public_router, prefix="/api/v1")
    app.include_router(
        ai_recruitment_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(
        ai_hr_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(
        ai_nav_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(
        ai_finance_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(
        ai_presales_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(
        hrd_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    # Harus didaftarkan SETELAH hrd_router: path literal seperti
    # /employees/selfservice-accounts di atas harus cocok duluan sebelum
    # jatuh ke /employees/{employee_id} milik router ini (Fase 23).
    app.include_router(
        hrd_employees_view_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(
        ess_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(
        notifications_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(
        esign_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(esign_webhook_router, prefix="/api/v1")  # webhook: tanpa guard lisensi
    app.include_router(
        google_integration_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    # callback: diakses lewat redirect browser dari Google, tanpa guard lisensi
    # (sama pola esign_webhook_router) -- keamanannya ditanggung `state` JWT.
    app.include_router(google_integration_public_router, prefix="/api/v1")
    app.include_router(billing_webhook_router, prefix="/api/v1")  # webhook: tanpa guard lisensi
    app.include_router(billing_router, prefix="/api/v1")
    # Akun billing (status/paket/subscribe/metode bayar/kwitansi): tanpa syarat
    # langganan aktif -- tenant menunggak tetap bisa membayar.
    app.include_router(billing_account_router, prefix="/api/v1")
    app.include_router(billing_sandbox_router, prefix="/api/v1")  # 404 di luar sandbox
    app.include_router(
        payroll_router,
        prefix="/api/v1",
        dependencies=[
            Depends(require_active_subscription()),
            Depends(require_roles("operations", "management", "hr")),
        ],
    )
    # Link approval klien ber-token: publik, dikontrol token + kedaluwarsa (ADR/PRD Fase 9).
    app.include_router(payroll_public_router, prefix="/api/v1")
    app.include_router(job_portal_router, prefix="/api/v1")
    # Link self-service onboarding kandidat ber-token: publik, sama pola.
    app.include_router(onboarding_public_router, prefix="/api/v1")
    # Portal monitoring klien ber-token: publik, read-only, sama pola.
    app.include_router(clients_public_router, prefix="/api/v1")
    app.include_router(
        bpjs_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(
        finance_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    # Payment Request lintas bundle finance (PRD v2.0) — guard finance.
    app.include_router(
        payment_request_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(
        accounting_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(
        accounting_tx_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(apps_router, prefix="/api/v1")
    app.include_router(rates_router, prefix="/api/v1")
    # Chat Workspace (Fase 11): gratis di semua paket — tanpa guard lisensi.
    app.include_router(chat_router, prefix="/api/v1")
    # Page tree hierarkis workspace (Fase 7 polish): gratis untuk staf internal.
    app.include_router(pages_router, prefix="/api/v1")
    # Fase 12: fitur AI kolaborasi ter-guard lisensi ai_addon (chat dasar tetap gratis).
    app.include_router(
        chat_ai_router,
        prefix="/api/v1",
        dependencies=[Depends(require_active_subscription())],
    )
    app.include_router(chat_ws_router, prefix="/api/v1")
    # Absensi harian: bagian dari people_ops (PRD v2.0) — guard bundle.
    app.include_router(
        attendance_router,
        prefix="/api/v1",
        dependencies=[
            Depends(require_active_subscription()),
            Depends(require_roles("operations", "hr", "management")),
        ],
    )
    app.include_router(dashboard_router, prefix="/api/v1")
    app.include_router(files_router, prefix="/api/v1")

    @app.get("/health/live")
    def health_live():
        return {"status": "ok"}

    @app.get("/health/ready")
    def health_ready():
        return {"status": "ok"}

    return app


app = create_app()
