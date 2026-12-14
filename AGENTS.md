# AGENTS.md

Guidance for AI coding agents working in this repo.

## Stack

- **Backend** (`backend/`): FastAPI modular monolith, Python 3.12+, SQLAlchemy 2, Alembic. Install the locked versions CI/production use: `pip install -r requirements-dev.lock && pip install --no-deps -e .` into `backend/.venv`.
- Dependency versions are locked in `backend/requirements.lock` (runtime, used by the Docker image) and `backend/requirements-dev.lock` (CI). `pyproject.toml` only declares lower bounds. After changing dependencies, regenerate both as universal locks (platform markers, so they install on Linux CI/Docker **and** Windows dev): `uv pip compile pyproject.toml --universal --python-version 3.12 -o requirements.lock` and the same with `--extra dev -o requirements-dev.lock`.
- **Frontend** (`frontend/`): React 18 + TypeScript + Vite + Tailwind + TanStack Query. Unit tests: Vitest (`npm test`). ESLint is configured (`npm run lint`, hooks rules only; warnings do not fail CI) and there is a bundle-size budget (`npm run size`). Install with `npm ci` so the lockfile is respected.
- **Mobile** (`mobile/`): Flutter (internal staff app v1). Source ditulis manual tanpa SDK — sebelum build jalankan `flutter create . --org id.aeos --platforms=android,ios` untuk generate folder platform. Default API URL via `--dart-define=AEOS_API_URL`.
- Tooling config lives in **two** places: root `pyproject.toml` (ruff/mypy/pytest) and `backend/pyproject.toml` (deps, pytest). Ruff line-length is 100.

## Commands

Run backend commands from `backend/` (this is what the Makefile wraps):

```bash
make lint        # ruff check app tests  +  mypy app  (from repo root)
make test        # cd backend && pytest -q
make fmt         # ruff format + ruff check --fix
```

- Single test: `cd backend && python -m pytest tests/test_presales.py::test_name -q`
- Frontend verification (also the TS typecheck): `cd frontend && npm run build` (runs `tsc && vite build`)
- Tests don't need Docker/DB services: `conftest.py` swaps in in-memory SQLite via `dependency_overrides[get_db]` and sets `APP_ENV=test`.
- CI (`.github/workflows/ci.yml`) runs ruff on `backend`, mypy on `backend/app`, pytest from repo root; for the frontend `npm ci`, eslint, vitest, build and the bundle-size budget; pytest for `agent/` and `avatar-worker/`; and Docker builds — mirror these locally before pushing.
- Test auth helper `_auth_header` seeds an admin **directly via DB**, then logs in: `/auth/register` is admin-only by design.

## Config & environment quirks

- Settings come from `backend/app/core/config.py` (pydantic-settings). It loads **both** `backend/.env` and the repo-root `.env`. Copy `.env.example` to repo-root `.env`.
- Empty env vars are treated as **unset** (`_empty_to_none` validator): leaving `DATABASE_URL=` blank selects local mode — SQLite at `data/aeos.db`, uploads at `data/uploads/` (all gitignored).
- On startup (non-test), the app runs `Base.metadata.create_all`, ensures storage, and creates the admin user from `ADMIN_EMAIL`/`ADMIN_PASSWORD`. Alembic has a **baseline migration** covering the whole schema (`alembic/versions/`); production/PostgreSQL should run `alembic upgrade head` (URL: `ALEMBIC_DATABASE_URL` → `DATABASE_URL` → local SQLite). After changing models, regenerate with `alembic revision --autogenerate` — `backend/tests/test_migrations.py` fails if migrations drift from `Base.metadata`.
- `APP_ENV != "test"` gates startup side effects — keep this behavior when touching `main.py`.

## Multi-tenancy

- Shared schema: semua model bisnis mewarisi `TenantMixin` (`app/core/tenancy.py`), filter & injeksi `tenant_id` otomatis via listener SQLAlchemy; konteks tenant disetel `TenantContextMiddleware` dari klaim `tid` JWT.
- Jangan tambahkan kolom/relasi bisnis tanpa `TenantMixin`, dan jangan pernah bypass filter kecuali lewat opsi eksplisit `include_with_loader_criteria=False` (dipakai auth/platform).
- Endpoint `/platform/*` khusus role `platform_admin` (akun tanpa tenant, guard `require_platform_admin()` — bukan `require_roles`). Provisioning tenant membuat sekaligus admin pertamanya.
- Email user unik **global** (batasan v1 agar login tanpa subdomain tetap sederhana); tenant ditangguhkan otomatis gagal login.

## Adding a domain module

Follow the existing pattern exactly (template: `backend/app/modules/presales`):

1. Create `models.py` / `schemas.py` / `service.py` / `router.py`.
2. Register the router in `backend/app/main.py` under prefix `/api/v1`.
3. Import the models module in `backend/alembic/env.py` (needed for future autogenerate).
4. Add tests in `backend/tests/`.

Routers use module-level guards: `dependencies=[Depends(get_current_user), Depends(require_roles(...))]` — replicate role restrictions per domain.

## Frontend notes

- Dev proxy: Vite forwards `/api` → `127.0.0.1:8000`; API client (`frontend/src/api/client.ts`) defaults `VITE_API_URL` to relative `/api/v1`. Only set `VITE_API_URL` for Docker builds.
- JWT lives in localStorage key `aeos_token`; 401 clears it.

## Conventions

- Docs, comments, and commit-facing prose are written in **Indonesian** (Bahasa Indonesia); code identifiers stay English. Match this.
- Pre-commit runs ruff/ruff-format only on `backend/` paths.
