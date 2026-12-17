import os
from logging.config import fileConfig

# Model lintas core/ (dipanggil langsung dari core/llm.py, titik sentral
# semua panggilan AI — tidak ada satu modul bisnis yang jadi pemilik alami
# karena dipanggil dari 8 modul berbeda). Exception kedua setelah
# app.core.ratelimit ke konvensi "hanya import app.modules.*".
import app.core.ai_usage  # noqa: F401
import app.core.ratelimit  # noqa: F401
import app.modules.accounting.models  # noqa: F401
import app.modules.ai.models  # noqa: F401
import app.modules.ai_interview.models  # noqa: F401
import app.modules.attendance.models  # noqa: F401
import app.modules.audit.models  # noqa: F401
import app.modules.auth.models  # noqa: F401
import app.modules.billing.models  # noqa: F401
import app.modules.blacklist.models  # noqa: F401
import app.modules.chat.models
import app.modules.clients.models  # noqa: F401
import app.modules.esign.models  # noqa: F401
import app.modules.ess.models  # noqa: F401
import app.modules.finance.models  # noqa: F401
import app.modules.hrd.models  # noqa: F401
import app.modules.integrations.models  # noqa: F401
import app.modules.kpi.models  # noqa: F401
import app.modules.notifications.models  # noqa: F401
import app.modules.pages  # noqa: F401
import app.modules.payroll.models  # noqa: F401
import app.modules.platform.models  # noqa: F401
import app.modules.presales.models  # noqa: F401
import app.modules.rates.models  # noqa: F401
import app.modules.recruitment.models  # noqa: F401
import app.modules.talentpool.models  # noqa: F401
from alembic import context
from app.core.config import get_settings
from app.core.database import Base
from sqlalchemy import engine_from_config, pool

config = context.config
if config.config_file_name is not None:
    # `disable_existing_loggers=False` -- default True mematikan permanen
    # (`Logger.disabled = True`) semua logger APLIKASI yang sudah ada
    # (mis. `app.modules.recruitment.service`) begitu Alembic dijalankan
    # programatik di proses yang sama (bukan CLI sekali-jalan), karena
    # alembic.ini tidak tahu-menahu soal logger `app.*`. `caplog.at_level`
    # pytest cuma mereset `.level`/global disable-threshold, BUKAN flag
    # `.disabled` per-logger ini -- efeknya, tiap test setelah
    # `test_migrations.py` yang mengandalkan `caplog` untuk logger `app.*`
    # gagal senyap (records selalu kosong). Ditemukan lewat
    # `test_interview_ics_invite_failure_dicatat_ke_log_bukan_dibungkam`
    # yang konsisten gagal di full suite/CI tapi lolos kalau dijalankan
    # sendiri.
    fileConfig(config.config_file_name, disable_existing_loggers=False)

# Prioritas URL database:
# 1. ALEMBIC_DATABASE_URL (mis. untuk CI/test)
# 2. sqlalchemy.url yang sudah diset pemanggil Config
# 3. effective_database_url dari settings (DATABASE_URL / fallback SQLite lokal)
db_url = (
    os.getenv("ALEMBIC_DATABASE_URL")
    or config.get_main_option("sqlalchemy.url")
    or get_settings().effective_database_url
)
config.set_main_option("sqlalchemy.url", db_url)
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
