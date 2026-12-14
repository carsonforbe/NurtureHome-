# Milestone 1 report — Foundation and authentication

Date: 12 December 2026. Environment: development workspace, synthetic data only.

## Implemented functionality

- Django 5.1 + DRF project with development, test and production settings, PostgreSQL, Redis cache
  support, Celery configuration and environment-driven secrets.
- Custom email-based user model with `patient`, `nurse` and `admin` roles. Public registration
  creates patients only. `create_staff` CLI creates clinical/administrative accounts.
- Argon2 password hashing and Django password policy (minimum 10 characters).
- JWT authentication: 15-minute access token, 7-day rotating refresh token in an `HttpOnly`
  `SameSite=Strict` cookie, blacklist-on-rotation, session registry, session listing and
  revocation, and global sign-out.
- Account versioning (`auth_version`) to invalidate access tokens immediately after password
  change/reset, MFA disable or sign-out-all.
- TOTP MFA with encrypted secrets, QR provisioning URI, recovery codes (hashed, single use) and
  mandatory enrolment for nurses and administrators.
- Login and MFA lockouts, scoped rate limits, generic responses that do not disclose accounts.
- Single-use password reset by email, hashed storage and one-hour expiry.
- Append-only audit trail (model and queryset level) with administrator read API.
- Health endpoint with PostgreSQL and cache checks.
- React + TypeScript + Tailwind PWA: premium responsive landing page, sign-in, registration,
  second-factor setup/verification, recovery-code screen, forgot/reset password, protected portal,
  overview, security centre (MFA, sessions, password, sign-out-all) and profile.
- Design system components, loading/empty/error states, accessible forms and labels.
- Dockerfiles, staging compose stack, Nginx config, CI workflow, OpenAPI schema and documentation.

## Files created and modified

Backend:
- `backend/manage.py`, `backend/pytest.ini`, `backend/conftest.py`, `backend/requirements*.txt`
- `backend/config/{__init__,celery,urls,wsgi,asgi}.py`
- `backend/config/settings/{base,dev,test,prod}.py`
- `backend/apps/core/{apps,models,middleware,exceptions,pagination,views,crypto,serializers}.py`
- `backend/apps/audit/{apps,models,services,middleware,serializers,views,urls,admin}.py`
- `backend/apps/accounts/{apps,models,managers,permissions,mfa,tokens,authentication,serializers,errors,views,urls,admin,schema,emails}.py`
- `backend/apps/accounts/management/commands/create_staff.py`
- `backend/apps/accounts/migrations/0001_initial.py`, `backend/apps/audit/migrations/0001_initial.py`
- `backend/apps/accounts/tests/test_auth.py`
- `backend/Dockerfile`, `backend/scripts/dev.sh`, `backend/.env.example`
- `backend/docs/openapi.yaml` (generated)

Frontend:
- `frontend/src/{App,main,index.css}`, `frontend/vite.config.ts`, `frontend/tailwind.config.js`,
  `frontend/index.html`
- `frontend/src/lib/api.ts`, `frontend/src/context/AuthContext.tsx`
- `frontend/src/components/{ui,icons,AppShell,AuthLayout,SiteHeader,SiteFooter}.tsx`
- `frontend/src/pages/{Landing,Login,Register,Mfa,ForgotPassword,ResetPassword,NotFound}.tsx`
- `frontend/src/pages/app/{Overview,Security,Profile}.tsx`
- `frontend/Dockerfile`, `frontend/nginx.conf`, PWA icons and hero image

Project:
- `README.md`, `.gitignore`, `.github/workflows/ci.yml`, `docker-compose.yml`
- `docs/ARCHITECTURE.md`, `docs/API.md`, `docs/SECURITY.md`, `docs/DEPLOYMENT.md`,
  `docs/MILESTONES.md`, `docs/MILESTONE-1-REPORT.md`
- `deploy/env.example`

## Database changes

Migration `accounts.0001_initial`:
- `accounts_user`, `accounts_mfadevice`, `accounts_recoverycode`, `accounts_usersession`,
  `accounts_passwordresettoken`.

Migration `audit.0001_initial`:
- `audit_auditevent` with indexes on time, actor/email and action.

Framework tables: Django auth/admin/sessions, SimpleJWT outstanding and blacklisted tokens.

## API endpoints

Public: `GET /api/v1/health`, `POST /api/v1/auth/register`, `POST /api/v1/auth/login`,
`POST /api/v1/auth/mfa/verify`, `POST /api/v1/auth/refresh`, `POST /api/v1/auth/logout`,
`POST /api/v1/auth/password/reset/request`, `POST /api/v1/auth/password/reset/confirm`,
`POST /api/v1/auth/mfa/setup`, `POST /api/v1/auth/mfa/activate`.

Authenticated: `GET|PATCH /api/v1/auth/me`, `POST /api/v1/auth/logout-all`,
`POST /api/v1/auth/password/change`, `GET /api/v1/auth/sessions`,
`POST /api/v1/auth/sessions/{id}/revoke`, `POST /api/v1/auth/mfa/disable`.

Admin: `GET /api/v1/audit/events`. Docs: `/api/docs/`, schema `/api/schema`.

Full request/response detail is in [API.md](API.md) and the generated OpenAPI file.

## Test results

- Backend: `28 passed` in `apps/accounts/tests/test_auth.py`, run against PostgreSQL 16.
  Coverage includes registration validation, duplicate and weak inputs, phone normalisation,
  sign-in, lockout, disabled accounts, staff MFA enforcement, TOTP enrolment, TOTP login, wrong
  codes, recovery-code single use, patient MFA enablement, staff MFA protection, refresh rotation
  and replay rejection, logout, sign-out-all token invalidation, session listing/revocation,
  profile updates, password change, password reset, RBAC on audit, audit immutability and health.
- Django system check: no issues. Migration drift: none.
- OpenAPI schema generated and validated.
- Frontend: `npm run build` (TypeScript + Vite + PWA) passes.
- Browser verification with a synthetic patient account: landing page, sign-in, portal overview,
  MFA enrolment and recovery codes, sign-out, MFA sign-in, sessions endpoint, mobile landing at
  390px with no horizontal overflow.
- Not browser-tested: registration form, password reset screens, nurse/admin screens. These are
  backed by API tests but need a UI pass in a later milestone.

## Outstanding issues

- No production or staging hosting, DNS, TLS certificate or SMTP account exists yet.
- Private GitHub repository and deployment environments are not created (no repository access in
  this workspace). CI workflow is ready.
- Local Redis is unavailable; development falls back to process-local caching. Production requires
  Redis and refuses to start without it.
- Celery is configured but has no notification tasks until Milestone 6.
- Email ownership verification and recovery-code regeneration are not implemented.
- Audit logs are database-only; external immutable log shipping must be added in Milestone 7.
- Terms of service and privacy notice pages are placeholders in copy only, not legal documents.
- Real clinical data must not be entered until governance, ODPC, Digital Health Agency and
  professional requirements are complete.
- The local PostgreSQL cluster is a user-space development instance; it is not suitable for any
  shared or production use.

## Deployment instructions

Short form; full instructions in [DEPLOYMENT.md](DEPLOYMENT.md).

1. Provision PostgreSQL 16 and Redis 7; configure TLS and least-privilege credentials.
2. Set environment variables from `backend/.env.example` (development) or `deploy/env.example`
   (compose). Use `config.settings.prod`; set `DEBUG=false`, secure cookies and exact hosts/origins.
3. Generate `DJANGO_SECRET_KEY`, separate `JWT_SIGNING_KEY` and `MFA_ENCRYPTION_KEY`; store them in
   a secret manager.
4. Build backend and frontend images; run `python manage.py migrate --noinput`.
5. Start Gunicorn and the Celery worker; serve the frontend with Nginx.
6. Create the founding administrator with `create_staff --role admin`; enrol MFA at first sign-in.
7. Check `GET /api/v1/health`, then run the CI pipeline and a synthetic-account smoke test.

## Next milestone

**Milestone 2 — Public website and patient application.** Services catalogue, real pricing,
patient/family accounts and authorisations, appointment booking, service-area checks and
appointment management. Authentication from Milestone 1 is the entry point; no rework of the
account model is planned.
