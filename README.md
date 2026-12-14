# Nurture Homecare Services

Nurse-led home care platform for Nairobi, Kenya. Patients discover care, request home visits and
keep their care circle in one private place. Nurses and administrators get separate, permissioned
workspaces on the same backend.

**Current status: Milestones 1–7 complete.** The platform is not yet approved for live clinical
use. M-Pesa payments run through PesaCore. In-app notifications, email and SMS
messages, visit reminders, message preferences and location pins are live; SMS waits for a gateway
key, so the portal shows a call button that dials the nurse or the office from the patient's phone. Email confirmation, recovery-code rotation and encrypted credential documents are live. The
security checklist, regulatory evidence and incident plan are in `docs/`; external penetration
testing and the ODPC and Digital Health Agency filings are still open. Use synthetic data only until
a go-live review is complete.

Brand: **Nurture Homecare Services** — *Reliable · Caring · Professional*.

## Stack

| Layer | Technology |
| --- | --- |
| Frontend | React, TypeScript, Tailwind CSS, Vite, PWA |
| Backend | Python 3.12, Django 5.1, Django REST Framework |
| Data | PostgreSQL 16, Redis 7 |
| Async | Celery |
| Auth | JWT access tokens, HttpOnly refresh cookies, TOTP MFA, role permissions |
| Payments | PesaCore M-Pesa (payment prompt, verified webhooks, recorded refunds) |
| API docs | OpenAPI 3 (drf-spectacular) at `/api/docs/` |

## Repository layout

```
backend/          Django API, migrations, tests, Dockerfile, OpenAPI schema
frontend/         React PWA, reusable UI components, Nginx production image
docs/             Architecture, API, security, deployment, milestones
.github/          CI workflow (tests, migration drift, schema, frontend build)
docker-compose.yml  Staging-oriented stack with PostgreSQL, Redis, Celery, Nginx
```

## Local development

### 1. Database

Use Docker (recommended):

```bash
docker run --name nhc-postgres -e POSTGRES_PASSWORD=postgres -e POSTGRES_DB=mobile_nurse \
  -p 5432:5432 -d postgres:16
```

This workspace has a user-space PostgreSQL cluster in `backend/.pgdata`. Start it with:

```bash
backend/.venv/lib/python3.12/site-packages/pgserver/pginstall/bin/pg_ctl \
  -D backend/.pgdata -l backend/.pgdata/server.log start
```

### 2. Backend

```bash
cd backend
python3 -m venv .venv
./.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env        # edit DATABASE_URL and debug values
./.venv/bin/python manage.py migrate
./.venv/bin/python manage.py seed_catalogue   # initial areas and services; editable in admin
./.venv/bin/python manage.py runserver 0.0.0.0:8000
```

Create clinical or administrative accounts only through the CLI (no public staff registration):

```bash
./.venv/bin/python manage.py create_staff --email nurse@example.com --name "Nurse Name" --role nurse
```

The account must enrol an authenticator app at first sign-in.

### 3. Frontend

```bash
cd frontend
npm install
npm run dev        # http://localhost:3000, proxies /api to :8000
```

### 4. Checks

```bash
cd backend && ./.venv/bin/python -m pytest
cd frontend && npm run build
```

## Implemented

- Account security: email sign-in, patient/nurse/admin roles, TOTP MFA, recovery codes, sessions,
  password change and reset, audit trail.
- Live service catalogue and Nairobi service areas with prices and travel fees.
- Patient profile and care circle. Family care requires a recorded authorisation.
- Home visit booking: date and window availability, lead time, daily capacity, server-side prices,
  address, consent and a unique booking reference.
- Nurse workspace: professional profile, credential records, weekly availability, time off and a
  personal visit schedule.
- Administrator assignment: requested visits are matched only to verified nurses with a current
  licence, no time off and no conflicting visit.
- Authorised, visit-specific patient summaries. Nurses cannot browse unrelated patient records.
- Visit documentation: on-the-way and in-progress states, controlled completion or missed visit,
  clinical observations with plausibility checks, consent capture, and a closed record after
  completion.
- Patient appointment views show the assigned nurse and visit status, never clinical notes.
- Administration dashboard: booking oversight with recorded cancellation and rescheduling; nurse and
  credential verification; customer search and suspension; service and price management; service
  coverage; a manual payment and refund ledger; complaints; and an operations report.
- An M-Pesa prompt for the unpaid balance of each appointment, with HMAC-verified webhooks, a
  server-side verify call, idempotent events and administrator reconciliation. Transaction state
  comes only from verified provider data.
- Email and SMS notices for visit requests, confirmations, moves, cancellations and assignments,
  plus a one-per-visit reminder sweep. Every attempt is logged with its state, attempt count and
  error; temporary failures retry with backoff. Templates are editable and reject unknown fields,
  and clinical detail is never placed in a message.
- Message preferences per account: email, SMS, reminders and booking updates, with in-app always on.
- Location pins at booking, checked against each Nairobi service area's centre and radius, and a
  Google Maps directions link for the assigned nurse.
- Provider refunds with a reason, a refund record and ledger update; manual refunds of gateway
  money are refused.
- In-app notifications for visit requests, confirmations, moves, cancellations, payments, refunds,
  credential reviews and complaint decisions, with an unread badge, dropdown and full page.
- Paged administrator lists (`page`/`page_size`) instead of a fixed 200-row cut.
- Suspending an account revokes its sessions immediately and blocks further assignment.
- Email confirmation with a signed, single-use, 24-hour link; an unverified account is flagged but
  not locked out.
- Recovery-code rotation with password and current code; old codes stop at once.
- Encrypted credential documents: content-checked upload, Fernet at rest, owner and administrator
  download only, every access audited.
- Retention command for expired sessions, spent tokens, read notifications and finished messages,
  with a dry run and an audit record.
- Backup and restore scripts that write a dump, a media archive and checksums, and refuse a restore
  without explicit confirmation.
- Security checklist, ODPC and Digital Health Agency evidence map, and an incident plan with a
  tabletop rehearsal.
- Premium responsive PWA with the Nurture Homecare brand.

## Documentation

- [Architecture](docs/ARCHITECTURE.md)
- [API endpoints](docs/API.md) and generated [OpenAPI schema](backend/docs/openapi.yaml)
- [Security and compliance](docs/SECURITY.md) · [security checklist](docs/SECURITY-CHECKLIST.md)
- [Regulatory evidence](docs/REGULATORY-EVIDENCE.md) · [incident response](docs/INCIDENT-RESPONSE.md)
- [Deployment](docs/DEPLOYMENT.md)
- [Milestones](docs/MILESTONES.md)
- [Milestone 1 report](docs/MILESTONE-1-REPORT.md) · [Milestone 2 report](docs/MILESTONE-2-REPORT.md) · [Milestone 3 report](docs/MILESTONE-3-REPORT.md) · [Milestone 4 report](docs/MILESTONE-4-REPORT.md) · [Milestone 5 report](docs/MILESTONE-5-REPORT.md) · [Milestone 6 report](docs/MILESTONE-6-REPORT.md) · [Milestone 7 report](docs/MILESTONE-7-REPORT.md)

## Emergency notice

Nurture Home Care is not an emergency service. People with chest pain, breathing difficulty, severe
bleeding, stroke symptoms or a sick newborn must call 999 or 112 or go to an emergency department.
Emergency routing is explicitly excluded from the ordinary booking flow.

## Licence and ownership

Proprietary. © Nurture Homecare Services. All rights reserved.
