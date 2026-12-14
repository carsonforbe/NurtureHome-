# Deployment

## Environments

| Environment | Settings | Purpose | Data |
| --- | --- | --- | --- |
| Development | `config.settings.dev` | Local build | Synthetic only |
| Test / CI | `config.settings.test` | Automated checks | Ephemeral test database |
| Staging | `config.settings.prod` | Pre-release verification | Synthetic or de-identified only |
| Production | `config.settings.prod` | Live service | Real patient data after governance approval |

Use separate PostgreSQL databases, Redis instances, object storage buckets, domains and secrets for
staging and production. Never copy production data into development.

## Environment variables

| Variable | Required | Notes |
| --- | --- | --- |
| `DJANGO_SETTINGS_MODULE` | yes | `config.settings.prod` for deployed services |
| `DJANGO_SECRET_KEY` | yes | Random, at least 50 characters; secret manager |
| `JWT_SIGNING_KEY` | yes | Separate random value; supports planned rotation |
| `MFA_ENCRYPTION_KEY` | yes | Fernet key; back up separately from the database |
| `DOCUMENT_ENCRYPTION_KEY` | yes | Separate Fernet key for credential documents |
| `EMAIL_VERIFICATION_TIMEOUT_SECONDS` | optional | Confirmation link lifetime. Default 86400. |
| `RETENTION_SESSION_DAYS` | optional | Expired session retention. Default 90. |
| `RETENTION_TOKEN_DAYS` | optional | Spent token retention. Default 30. |
| `RETENTION_NOTIFICATION_DAYS` | optional | Read notification retention. Default 180. |
| `RETENTION_MESSAGE_DAYS` | optional | Finished message retention. Default 180. |
| `DATABASE_URL` | yes | TLS PostgreSQL URL with a least-privilege user |
| `REDIS_URL` | yes | Cache and throttling; TLS in managed services |
| `CELERY_BROKER_URL` / `CELERY_RESULT_BACKEND` | yes | Redis URLs |
| `ALLOWED_HOSTS` | yes | Comma-separated hostnames |
| `CORS_ALLOWED_ORIGINS` | yes | Exact app origin(s) |
| `CSRF_TRUSTED_ORIGINS` | yes | Exact app origin(s) |
| `FRONTEND_URL` | yes | Used in password-reset emails |
| `EMAIL_BACKEND` | yes | `django.core.mail.backends.smtp.EmailBackend` or `apps.messaging.email_backend.ResendEmailBackend`. There is no console fallback outside development. |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS` | SMTP route | Transactional email over SMTP |
| `RESEND_API_KEY` | Resend route | Sends over HTTPS instead of SMTP |
| `DEFAULT_FROM_EMAIL` | yes | Verified sender on a domain with SPF, DKIM and DMARC |
| `PESACORE_API_KEY` / `PESACORE_WEBHOOK_SECRET` | for online payment | From the PesaCore dashboard; settlement details must be approved before KES can be collected |
| `PESACORE_REDIRECT_URL` | optional | Patient page after the M-Pesa prompt |
| `LOG_FILE` / `LOG_DIR` | optional | JSON log path. Default `logs/application.jsonl` |
| `LOG_SHIP_URL` / `LOG_SHIP_TOKEN` | for log shipping | HTTPS collector that accepts NDJSON with a Bearer token |
| `REFRESH_COOKIE_SECURE` | yes | `true` in staging and production |
| `SECURE_SSL_REDIRECT` | recommended | Keep `true`; terminate TLS at the edge or proxy |
| `LOG_LEVEL` | optional | Default `INFO` |
| `BOOKING_WINDOW_CAPACITY` | optional | Visits per window across the business. Default 2. |
| `BOOKING_HORIZON_DAYS` | optional | How far ahead patients can book. Default 14. |
| `BOOKING_LEAD_HOURS` | optional | Minimum notice. Default 4. |
| `BOOKING_CONSENT_VERSION` | optional | Consent version label stored on appointments. |

Generate a Fernet key:

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Never place real keys in files, tickets or chat.

## Prove real email delivery

The server now refuses to start when mail has no route. A missing key is a startup error, not a
console print. `manage.py check`, Gunicorn, Celery and every management command all run the same
check. The console backend is allowed only when `DEBUG` is on, or with `EMAIL_ALLOW_CONSOLE=true`
on a development box.

Pick one route and set exactly these values.

Route A, Resend over HTTPS (no SMTP server):

```
EMAIL_BACKEND=apps.messaging.email_backend.ResendEmailBackend
RESEND_API_KEY=re_your_key
DEFAULT_FROM_EMAIL=Nurture Homecare <no-reply@your-verified-domain>
```

Create the key at https://resend.com/api-keys and verify the sending domain in Resend first
(DNS records for SPF and DKIM). The From address must use that domain, or the provider refuses
the message.

Route B, SMTP from your mail host:

```
EMAIL_BACKEND=django.core.mail.backends.smtp.EmailBackend
EMAIL_HOST=smtp.your-provider.example
EMAIL_PORT=587
EMAIL_HOST_USER=your-smtp-user
EMAIL_HOST_PASSWORD=your-smtp-password
EMAIL_USE_TLS=true
DEFAULT_FROM_EMAIL=Nurture Homecare <no-reply@your-domain>
```

Then send one message and keep the provider id:

```bash
docker compose exec backend python manage.py send_test_email carsonforbe@gmail.com
# or, on a VM:
python manage.py send_test_email carsonforbe@gmail.com
```

The command refuses the console backend. On Resend it prints the provider message id; open the
Resend dashboard and match that id to the delivery state. On SMTP it prints the host that accepted
the message. The proof is the message in the inbox plus that id. A printed message is not proof.

The command fails with a named variable when one is missing, for example `EMAIL_HOST is empty.`
Use `--allow-console` only to look at the design on a development box.

## Vercel services (preview only)

`vercel.json` defines two services: `backend` (Django, root `backend/`) and `frontend` (Vite,
root `frontend/`). Public traffic enters on one domain.

| Path | Goes to |
| --- | --- |
| `/api/...` | `backend` |
| everything else | `frontend` |

The Django admin is not exposed by this project. Deploy it separately, for example on the
container stack below, and keep it off the public Vercel domain.

The single-page app calls the API with relative `/api/v1` paths, so it uses the same origin. No
service binding is declared: the browser reaches the API through the public route, and the API
does not call the frontend during a request. `FRONTEND_URL` only builds links in email, so it
stays a public URL.

Set these project environment variables in Vercel:

| Variable | Value |
| --- | --- |
| `DJANGO_SETTINGS_MODULE` | `config.settings.prod` |
| `DJANGO_SECRET_KEY`, `JWT_SIGNING_KEY`, `MFA_ENCRYPTION_KEY` | fresh generated secrets |
| `DATABASE_URL` | hosted PostgreSQL |
| `REDIS_URL` | hosted Redis. The production settings stop without it |
| `ALLOWED_HOSTS` | the Vercel domain and your custom domain |
| `FRONTEND_URL`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS` | `https://<your-domain>` |
| mail route and `PESACORE_*` | see the sections above |

Run migrations from a machine that can reach the database:

```bash
cd backend
vercel env pull .env.local
DJANGO_SETTINGS_MODULE=config.settings.prod python manage.py migrate
```

Limits to know before go-live:

- Vercel Functions do not run the Celery worker or beat. Email and SMS then wait in the outbox,
  and the reminder sweep does not run. Run the worker on a host, or move delivery to a queue
  service.
- Uploaded nurse documents are written to local `media/`. The function disk is temporary, so use
  an object store before you rely on those files.
- The Django admin is not routed here. It needs its static files, so run it on a host that can
  serve them.

`vercel dev` runs both services locally. Use `DJANGO_SETTINGS_MODULE=config.settings.dev` there.

## Container deployment (staging)

`docker-compose.yml` builds the Django API, Celery worker and Nginx-served frontend, with
PostgreSQL and Redis. Create a root `.env` (gitignored) or inject variables through the platform.

```bash
cp deploy/env.example .env       # fill values; keep it out of git
docker compose build
docker compose up -d
docker compose exec backend python manage.py migrate
docker compose exec backend python manage.py create_staff \
  --email founder@example.com --name "Founder" --role admin
```

The frontend is exposed on port 8080 by default. Put a TLS-terminating load balancer or reverse
proxy in front of it and forward only HTTPS. Set `ALLOWED_HOSTS` and the origin variables to the
public domain. Do not expose PostgreSQL or Redis publicly.

## Manual VM deployment

1. Provision Ubuntu 24.04 LTS, a non-root deploy user, firewall (22/80/443 only) and automatic
   security updates.
2. Install PostgreSQL 16, Redis 7, Nginx and Python 3.12. Put PostgreSQL and Redis on private
   network interfaces or managed services with TLS.
3. Clone the private repository, create `/srv/mobile-nurse`, install
   `backend/requirements.txt` in a virtualenv and build the frontend with `npm ci && npm run build`.
4. Configure environment variables via systemd `EnvironmentFile` with mode `0600`, owned by the
   service user.
5. Run `python manage.py migrate --noinput` and `python manage.py collectstatic --noinput`.
   Run `python manage.py seed_catalogue` once, then review prices and service areas in Django admin.
6. Complete nurse onboarding before taking real bookings:
   - Create the nurse with `python manage.py create_staff`; they must enrol a second factor at
     first sign-in.
   - The nurse completes the professional profile, submits the nursing licence and sets weekly
     availability and time off.
   - An administrator verifies the profile and licence credential in Django admin. Check the
     licence against the Nursing Council record before verification.
   - Confirm the nurse appears in `/operations/nurses` with `is_assignable: true`.
7. Run Gunicorn (`config.wsgi:application`, 3 workers, 60s timeout) behind Nginx. Serve the built
   frontend from `/var/www/mobile-nurse`, proxy `/api/` to Gunicorn, and set security headers.
8. Run Celery with `celery -A config worker --loglevel=INFO --concurrency=2`.
9. Obtain a certificate (Let's Encrypt), enable HTTP/2 and TLS 1.2+, and keep port 80 for ACME
   redirect only.

## Database and backups

- Managed PostgreSQL with automatic daily backups and point-in-time recovery is preferred.
- If self-managed: `pg_dump -Fc` at least daily, encrypt with `age`/GPG, store in a separate
  account/region, and keep 30 daily, 12 weekly and 12 monthly copies.
- Test a restore into a scratch database every quarter. Record the result.
- Back up `MFA_ENCRYPTION_KEY` and `DJANGO_SECRET_KEY` to the secret manager, not with the database.
- `scripts/backup.sh` writes a database dump, media archive and SHA-256 file. Point `BACKUP_DIR` at
  encrypted off-site storage and run it daily.
- `scripts/restore.sh` restores both parts and requires `RESTORE_CONFIRM=yes`. A local drill restored
  6 users and 1 document from a scratch database on 14 December 2026.
- Credential documents are application-encrypted before storage, so the media bucket does not need
  to decrypt them. Back up `DOCUMENT_ENCRYPTION_KEY` with the secret manager; without it the files
  cannot be read.
- Key rotation is manual. Decrypt every document with the old key and re-encrypt with the new one
  before removing the old key.
- Schedule `python manage.py purge_expired` daily. Run `--dry-run` once and read the counts first.

## CI/CD

`.github/workflows/ci.yml` runs on push and pull request:

- Django system checks, migration drift check, OpenAPI validation.
- Full pytest suite against PostgreSQL and Redis services.
- Frontend `npm ci` and production build.

A deployment pipeline should, in order: run CI on a tagged commit, build immutable images, run
migrations as a one-off job, deploy backend and worker, deploy frontend, check `/api/v1/health`,
then smoke-test sign-in with a synthetic account. Keep the previous image tag for rollback.
Environments must require manual approval for production.

## Health and monitoring

- `GET /api/v1/health` returns `200` only when PostgreSQL and the cache respond.
- Alert on 5xx rate, login failure spikes, audit write failures, queue depth and database
  connections.
- Application logs are JSON lines in `LOG_FILE`, rotated at 20 MB with five backups. Run
  `scripts/ship-logs.sh` from cron every minute with `LOG_SHIP_URL` and `LOG_SHIP_TOKEN`. The
  script keeps a byte checkpoint in `LOG_FILE.shipped`, sends only complete lines and re-sends what
  a failed POST did not accept. The request ID links an API response to its log lines.
- Point the collector at storage with access control and a defined retention period. Test one
  shipped line after each change to the collector.
- Alert on a successful sign-in from a new country, a document download outside business hours and
  a burst of 401 or 403 responses. The incident tabletop found these alerts missing.
- Never log request bodies, tokens, passwords, OTPs or clinical data.

## Launch gate

Do not enable live patient care until:

- Milestones 4–8 are complete and tested.
- The clinical safety review, data protection impact assessment, ODPC registration, Digital Health
  Agency assessment and professional insurance are documented.
- Penetration testing is complete and critical/high findings are closed.
- Backup restore, incident response and on-call escalation have been rehearsed.
- Real credentials, domains, TLS and email sender verification are in place.
