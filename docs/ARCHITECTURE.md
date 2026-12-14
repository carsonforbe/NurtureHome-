# Architecture

## Purpose

Nurture Homecare Services is a single platform with three interfaces:

1. Public website and patient portal.
2. Private nurse workspace.
3. Administrative dashboard.

All three use one Django API and one PostgreSQL database. The React app is a PWA. It is the only
browser client in Milestones 1–3; nurse and administrator views are role-gated in the same app.

## System context

```mermaid
flowchart LR
  Patient[Patient / family] --> Web[React PWA]
  Nurse[Registered nurse] --> Web
  Admin[Administrator] --> Web
  Web -->|HTTPS JSON| API[Django + DRF]
  API --> DB[(PostgreSQL)]
  API --> Redis[(Redis cache / Celery broker)]
  API --> Mail[Email provider]
  Worker[Celery worker] --> Redis
  Worker --> DB
  API -->|HTTPS| PesaCore[PesaCore]
  PesaCore -->|M-Pesa prompt| Patient
  PesaCore -->|signed webhook| API
```

Milestones 1–6 implement the web, API, PostgreSQL, Redis configuration, audit trail, account
security, service catalogue, care circle, booking engine, appointment history, nurse workforce,
visit assignment, clinical visit records, the administration dashboard, Paystack payments,
in-app notifications, email and SMS delivery with reminders, location pins with directions,
M-Pesa collection through PesaCore, data-subject requests and JSON log shipping.
A Celery worker and beat process run the delivery sweep and the reminder sweep.

## Backend structure

```
backend/
  config/                 settings (base, dev, test, prod), URLs, Celery, WSGI/ASGI
  apps/core/              health check, pagination, error envelope, request context, crypto
  apps/accounts/          custom user, roles, MFA, sessions, reset tokens, auth API
  apps/audit/             append-only audit trail and administrator read API
  apps/catalogue/         services, prices and Nairobi service areas
  apps/patients/          patient profile, care recipients and family authorisation
  apps/bookings/          availability, booking rules, appointments and cancellation
  apps/nurses/            professional profiles, credentials, availability and time off
  apps/visits/            visit records, observations and consent capture
  apps/operations/        administration dashboard: assignment, nurses, customers, catalogue,
                          payments, complaints and reports
  apps/payments/          PesaCore M-Pesa client, gateway transactions, webhook events and refunds
  apps/privacy/           data-subject requests and the per-account data export
  apps/notifications/     in-app notification feed and message preferences
  apps/messaging/         approved templates, outbox, email/SMS delivery, reminders
  conftest.py             test fixtures
  docs/openapi.yaml       generated schema
```

### Settings

- `config.settings.base` holds shared configuration and reads `.env` in development.
- `dev`, `test` and `prod` extend it. Production refuses to start without a real secret key,
  allowed hosts, Redis and secure cookies.
- Secrets come from environment variables only. `.env` is gitignored; `.env.example` is the
  template. No credential is committed.

### Data model (Milestone 1)

| Model | Purpose | Key controls |
| --- | --- | --- |
| `accounts.User` | Email sign-in identity, role, contact details | Unique case-normalised email, Argon2 hash, `auth_version` |
| `accounts.MFADevice` | TOTP enrolment | One per user, secret encrypted with Fernet, confirmed timestamp |
| `accounts.RecoveryCode` | One-time backup codes | Hashed with Argon2; single use enforced atomically |
| `accounts.UserSession` | Refresh-token session registry | JTI, family, IP, device, expiry, revocation |
| `accounts.PasswordResetToken` | Single-use reset records | Hashed token, expiry, use timestamp |
| `audit.AuditEvent` | Security and operational trail | Append-only at model and queryset level; read-only admin |
| `token_blacklist.*` | SimpleJWT outstanding/blacklisted tokens | Built-in rotation and revocation support |

Roles are `patient`, `nurse` and `admin`. Self-registration always creates a patient. Nurses and
administrators are created by an existing administrator or the `create_staff` management command.

### Authentication flow

```mermaid
sequenceDiagram
  participant B as Browser
  participant A as API
  participant D as Database
  B->>A: POST /auth/login (email, password)
  A->>D: Verify password, check active account, rate limits
  alt Staff without MFA
    A-->>B: 200 mfa_required, setup_required, short-lived setup token
    B->>A: POST /mfa/setup (Bearer setup token)
    A-->>B: TOTP secret + otpauth URI
    B->>A: POST /mfa/activate (setup token + TOTP)
    A-->>B: Recovery codes + access token + refresh cookie
  else MFA enabled
    A-->>B: 200 mfa_required + short-lived MFA token
    B->>A: POST /mfa/verify (MFA token + code)
    A-->>B: Access token + refresh cookie
  else Patient without MFA
    A-->>B: Access token + refresh cookie
  end
```

- Access token: 15 minutes, held in memory by the React app, sent as `Authorization: Bearer`.
- Refresh token: 7 days, `HttpOnly`, `SameSite=Strict`, path `/api/v1/auth/`, rotated on every
  refresh. The old token is blacklisted and its session revoked.
- `X-Requested-With: XMLHttpRequest` is required on cookie endpoints to block cross-site form
  posts.
- Tokens carry `role`, `scope`, `amr` and `ver`. `ver` is checked against `User.auth_version` on
  every authenticated request. Password change, MFA disable, password reset and "sign out all"
  increment it, invalidating every access token immediately.
- Login failures are limited per email + IP; MFA failures per account. Both windows are
  configurable and cache-backed (Redis in staging/production).

### Roles and permissions

DRF permission classes enforce roles server-side:

- `IsPatient`, `IsNurse`, `IsAdmin`, `IsClinicalStaff`, `roles_required(*roles)`.
- `IsStaffWithMFA` requires an enrolled second factor for nurse and administrator accounts.
- Default permission is `IsAuthenticated`; the health endpoint is explicitly public.

The user's role cannot be set by the client. Registration forces `patient`.

### Audit trail

`audit.services.record()` writes authentication and account events: registration, sign-in success
and failure, lockouts, MFA changes, session revocation, password changes, resets and profile
updates. Records include actor, role, event code, target, IP, user agent, request id and metadata.
No passwords, secrets, tokens or clinical content are stored in audit metadata.

Administrators read events at `GET /api/v1/audit/events`. The model and queryset refuse updates and
deletes; Django admin is read-only.

### Error contract

All API errors use:

```json
{
  "error": {
    "code": "invalid_code",
    "message": "That code is not correct or has expired.",
    "details": {"field": ["..."]}
  }
}
```

This supports stable frontend branching and accessible error messages.

## Frontend structure

```
frontend/src/
  components/     UI primitives, icons, site header/footer, auth layout, app shell
  context/        AuthProvider (in-memory access token, silent refresh)
  lib/api.ts      Typed API client, error parsing, refresh retry
  pages/          marketing, auth, portal pages
```

- Design tokens live in `tailwind.config.js`: deep emerald, sage, bone, charcoal, Fraunces display
  type and Instrument Sans body type.
- Reusable primitives: `Button`, `Input`, `Alert`, `Badge`, `EmptyState`, `PageLoader`, `Logo`.
- Loading, empty and error states exist on auth, sessions, profile and security screens.
- The PWA uses `vite-plugin-pwa`, with an app manifest, icons and offline precache of static
  assets. API responses are never cached.
- The access token is not written to `localStorage`; refresh relies on the HttpOnly cookie.

### Data model (Milestone 3)

| Model | Purpose | Key controls |
| --- | --- | --- |
| `nurses.NurseProfile` | Professional identity and verification | One per nurse; verification is administrator-only; assignability checks active account, MFA, verification, accepting visits and a current verified licence |
| `nurses.NurseCredential` | Licence and supporting records | Nurse submits; administrator verifies or rejects; verified records are locked; expiry is checked at assignment |
| `nurses.NurseAvailability` | Weekly working windows | Monday–Saturday, end after start, no overlaps per day |
| `nurses.NurseTimeOff` | Leave and blocked dates | Starts today or later; blocks assignment |
| `visits.Visit` | Clinical visit record for an appointment | One per appointment; assigned nurse only; status flow; completion locks the record |
| `visits.Observation` | Vitals and clinical notes | Numeric plausibility ranges; server units; append-only through the API |
| `visits.VisitConsent` | Consent to care and data sharing | One record per kind; name, method, relationship and timestamp; completion needs granted treatment consent |

`bookings.Appointment` gains status `missed` and an index on nurse and date. The appointment remains
the scheduling and billing record; the visit is the clinical record.

### Assignment and visit flow

```mermaid
flowchart LR
  Requested[Requested appointment] -->|"admin assigns eligible nurse"| Confirmed[Confirmed + Visit scheduled]
  Confirmed --> EnRoute[On the way]
  EnRoute --> InProgress[In progress]
  InProgress -->|"summary + patient present + treatment consent"| Completed[Completed]
  Confirmed --> Missed[Not completed + reason]
  EnRoute --> Missed
  InProgress --> Missed
```

- Assignment is administrator-only. The server checks nurse assignment readiness, weekly window,
time off, double booking and locks the nurse/slot before writing.
- Reassignment is allowed only before the visit starts.
- A nurse can read a patient summary only through a visit assigned to that nurse. The summary
  contains appointment logistics, recipient details, booking notes and booking-consent metadata. It
  excludes the account holder's email, security settings and unrelated records.
- Completion requires a summary of at least 20 characters, confirmed patient presence and a granted
  consent to care. Completed or missed visits reject further notes, observations and consent.
- Observations are append-only through the API and have plausible numeric ranges. No diagnosis,
triage or prescribing is produced.

### Data model (Milestone 4)

| Model | Purpose | Key controls |
| --- | --- | --- |
| `operations.Complaint` | Concern logged by staff from a phone call, email or visit | Reference, category, linked account and appointment, status flow; a closing note is required to resolve or dismiss |
| `operations.Payment` | Money received for an appointment, entered by staff | Amount above zero, appointment must not be cancelled, partial or full refund with a reason and audit event |

Administration reuses existing records rather than duplicating them. Customers are patient
accounts, nurses are nurse profiles, and services and areas are the same catalogue the public site
reads. Suspending an account sets `is_active` false, increments `auth_version` so live access
tokens stop working, and revokes every registered session.

The manual ledger remains for cash, bank transfers and M-Pesa recorded by staff. PesaCore money is
written into the same ledger by the gateway service, so reports and receipts need no second source.

### Data model (Milestone 5)

| Model | Purpose | Key controls |
| --- | --- | --- |
| `payments.GatewayTransaction` | One M-Pesa request for an appointment | Amount fixed on the server as the unpaid balance; state written only from verified payloads; payer phone, provider payment ID, M-Pesa receipt, paid time and raw reply stored |
| `payments.PaymentEvent` | Every accepted webhook | Unique event key makes repeats harmless; signature flag, outcome and payload retained for audit |
| `payments.RefundRequest` | Refund recorded for an M-Pesa payment | Cannot exceed the unrefunded amount; marked `manual` because PesaCore has no refund API |
| `notifications.Notification` | Short in-app message for one account | Per-account feed, read timestamp, no clinical detail, trimmed to the newest 200 |

### Payment flow

1. The patient asks to pay. The server checks the appointment is active, computes the unpaid
   balance from the ledger, requires a valid M-Pesa number and whole shillings, and asks PesaCore
   for a prompt with our own reference. A recent prompt for the same balance is reused.
2. PesaCore sends the M-Pesa prompt to the phone. The customer approves it there; no card data
   reaches this system. A hosted checkout link is also returned for a customer without a phone.
3. The patient client calls verify after approval, and PesaCore posts a signed webhook in parallel.
4. Both paths pass through one function. It locks the row, compares the provider amount and
   currency with the request, writes the state, and on the first success writes one ledger entry
   and notifies the payer. A mismatched amount is marked failed and nothing is credited.
5. Webhooks are signed with HMAC-SHA256 over the raw body in `X-MK-Signature`. A duplicate event
   key returns 200 and changes nothing. Administrators can re-check one transaction or a batch.
6. A refund is sent back from the till or bank account, then recorded in the dashboard. PesaCore
   has no refund API, so the record is manual and the audit event says so.

### Messaging and location (Milestone 6)

| Model | Purpose | Key controls |
| --- | --- | --- |
| `messaging.MessageTemplate` | Editable email and SMS text per kind | Unique per kind and channel; only allowlisted placeholders; SMS capped at 320 characters |
| `messaging.OutboundMessage` | Every delivery attempt | Channel, recipient, rendered text, state, attempts, last error, provider reference, unique dedupe key |
| `notifications.NotificationPreference` | Per-account channel choices | One row per account; in-app is always on; checked before a row is queued |
| `bookings.Appointment.latitude/longitude` | Optional entrance pin | Validated server-side against the chosen area |
| `catalogue.ServiceArea.latitude/longitude/radius_km` | Coverage zone | Centre and radius managed by administrators; zero radius means address-only checks |

Message flow:

1. A booking, assignment, move or cancellation calls one helper with appointment facts only. No
   clinical field is passed in, and templates may use only the allowlisted placeholders.
2. The helper reads the active template for each channel, checks the account's preferences, renders
   the text and writes an outbox row with a dedupe key where one is required.
3. Rows are handed to Celery after the transaction commits. Delivery marks `sent` with a provider
   reference, or records the failure and schedules a backoff retry. A missing address or an unused
   channel is `skipped` or `suppressed` with the reason.
4. An unconfigured SMS gateway is never simulated: the row is `skipped` with "SMS gateway is not
   configured." and an administrator can retry later.
5. A beat task sweeps due rows every five minutes. A second task queues reminders for visits inside
   the reminder window, at most once per appointment and channel.

Location: a pin is optional. When sent, it must fall inside the chosen area's radius if that area
has a centre. The assigned nurse's visit detail carries a Google Maps directions link built from the
pin, or from the address when no pin was captured.

### Security and documents (Milestone 7)

| Model | Purpose | Key controls |
| --- | --- | --- |
| `accounts.User.email_verified_at` | Proof that the address is owned | Nullable; set only by a valid single-use link |
| `accounts.EmailVerificationToken` | Email confirmation links | SHA-256 hash only; nonce signed with `TimestampSigner`; 24-hour lifetime; superseded on resend |
| `nurses.NurseDocument` | Encrypted credential files | Fernet-encrypted bytes under `MEDIA_ROOT`; content sniffing; size cap; SHA-256; owner and optional credential link |

Confirmation flow: registration and "resend" create a token row and email a signed link. The link
carries the user id, a random nonce and a timestamp. Verification checks the signature, the age,
the stored hash and the unused state, then marks both the token and the account in one transaction.
An unverified account can still sign in and use care features; the profile shows an unverified
banner instead of blocking the person from their own records.

Document flow: the nurse uploads multipart form data. The API sniffs the magic bytes, enforces the
size cap, encrypts the content with the deployment key and writes the file plus metadata. Reads go
through the API only: the owner's route or the administrator route, each writing `document.uploaded`,
`document.downloaded` or `document.deleted`. A verified credential locks its file against deletion.

Retention: `purge_expired` removes expired sessions, spent tokens, read notifications and finished
messages after their configured windows. It never touches bookings, payments, visits, clinical
records or the audit trail, supports `--dry-run` and writes `system.retention_purged` with the counts.

Backup and restore: `scripts/backup.sh` writes a custom-format database dump, a media archive and a
SHA-256 file; `scripts/restore.sh` requires `RESTORE_CONFIRM=yes` and restores both. The scripts
read the same `DATABASE_URL` and `MEDIA_ROOT` as the app.

### Administration surface

- **Bookings**: filter and search every appointment; cancel on behalf of the business with a
  recorded reason; move an appointment when the assigned nurse is available.
- **Nurses**: review the credential queue, verify or reject a credential once, approve or withdraw a
  profile, read availability and time off, and suspend an account.
- **Customers**: search by name, email or phone; see visit counts and net amount paid; read the last
  20 appointments and payments; suspend or restore access.
- **Catalogue**: add services and areas, change prices and travel fees, pause or publish either.
  Bookings keep their snapshotted price.
- **Complaints**: log, review, resolve or dismiss with a closing note.
- **Payments**: record received money and refund it in part or in full; review PesaCore M-Pesa
  transactions, re-check them with the provider and record refunds.
- **Reports**: visit counts, unassigned and upcoming visits, verification queue, open complaints, net
  money, coverage by area and 30-day nurse workload.
- **Messages**: the email and SMS delivery log with filters, retry, a reminder sweep button and
  template editing through the API. A suppressed message cannot be retried.
- **Nurses (documents)**: the expanded nurse record lists encrypted credential files with a
  decrypted download for review. Every download is audited.

The React client renders these screens under `/app/admin/*` and hides them from other roles.
Permission is still decided by the server on every request.

## Design decisions

- **One client, role-gated.** Nurse and admin shells are routes in the same PWA, not separate apps.
  This keeps session behaviour, design and deployment consistent.
- **Session registry over stateless refresh.** It makes "active sessions" and revocation real, at
  the cost of one extra row per refresh rotation.
- **Append-only audit.** Clinical-grade attribution starts at the account layer, so the same
  pattern can extend to appointments and visit notes.
- **No mock data.** Milestone 1 exposes only implemented behaviour. Portal screens say plainly
  when a module is not yet available.
- **PostgreSQL in tests.** The suite runs on real PostgreSQL, matching production semantics.
- **Encryption in the application.** Credential documents are encrypted with Fernet before the
  storage layer sees them, so a leaked bucket or blob URL does not expose a licence. The trade-off
  is that key management and rotation are our responsibility, not the provider's.
- **Email verification is not a gate.** A person who can sign in can still see the care they
  arranged. Confirmation unlocks trust in the address, not access to the account.
