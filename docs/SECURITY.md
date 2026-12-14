# Security and privacy

This document records what is implemented, what depends on deployment configuration, and what
must be completed before live clinical use.

## Implemented in Milestones 1–7

### Identity and access

- Email sign-in with case-normalised addresses and Argon2 password hashing.
- Password policy: minimum 10 characters, similarity, common-password and numeric checks.
- Strong authentication: TOTP authenticator apps with encrypted secrets and one-time recovery
  codes hashed using Argon2. Mandatory for nurses and administrators, optional but encouraged for
  patients.
- Short-lived access tokens (15 min) and rotating refresh tokens (7 days) in `HttpOnly`,
  `SameSite=Strict`, secure cookies. Refresh rotation blacklists the old token and revokes its
  session.
- Session registry with device, IP, creation, last use and expiry. Users can review and revoke
  sessions.
- Immediate invalidation of access tokens after password change/reset, MFA disable or "sign out
  all" using `User.auth_version`.
- Server-side role permissions. Roles cannot be self-assigned. Staff accounts are created only by
  administrators or the CLI.
- Login and MFA brute-force lockouts, plus scoped rate limits.
- Password reset uses signed, single-use, one-hour tokens stored as hashes; accounts are not
  disclosed by the response.
- Consistent error envelope that does not reveal whether an email exists.

### Audit and monitoring

- Append-only audit events for account, authentication, MFA, session and password events.
- Audit records cannot be updated or deleted through the ORM or Django admin.
- Request IDs on every response; client IP captured through the trusted proxy header.

### Data protection in transit and at rest

- Production enforces HTTPS redirect, HSTS (one year, subdomains, preload), secure cookies,
  content-type sniffing protection and frame denial.
- External PostgreSQL and Redis are expected to use TLS in managed services. The application
  accepts encrypted connection strings; this must be configured at deployment.
- TOTP secrets are encrypted at rest with Fernet using `MFA_ENCRYPTION_KEY`.
- Recovery codes and password reset tokens are stored only as hashes.
- Credential documents are encrypted with Fernet (`DOCUMENT_ENCRYPTION_KEY`) before storage. The
  stored file is unreadable without the key; the database keeps only metadata and a SHA-256.
  Uploads are limited to PDF, PNG and JPEG by content sniffing and capped at `DOCUMENT_MAX_BYTES`.
- Files are served only by authorised API responses: the owning nurse or an administrator. Neither
  route exposes a storage path or public URL, and both write an audit event.
- Email addresses are proved with a signed, hashed, single-use, 24-hour link. A resend replaces the
  old link. An unverified address is flagged in the profile; it does not lock the person out.
- MFA recovery codes can be replaced with a password and a current code. The old set stops working
  at once and the change is audited.

### Booking, family and care-circle controls

- Family care recipients require a relationship, a written authorisation note and explicit consent.
  The confirmation time is stored and only the owning account can see or book for that person.
- The self care record is created automatically and cannot be deleted or converted to a family
  record. A recipient with appointments is protected from deletion.
- Booking consent covers (a) authority to arrange care and (b) sharing relevant details with the
  assigned nurse. The consent time and version are stored on the appointment.
- Visit fees and travel fees are calculated from active service and area records on the server.
  Client-supplied prices are ignored.
- Only active services and covered areas can be booked. Dates are limited to Monday–Saturday, a
  14-day horizon and a four-hour lead time. Capacity is enforced under a PostgreSQL advisory lock.
- No payment confirmation is accepted from the client. Only a signed PesaCore webhook or an
  authenticated status call can mark money as received.
- No clinical diagnosis, prescribing or triage is implemented. Booking notes are operational, not a
  clinical record, and the UI directs emergencies to 999 or 112.

### Clinical access and visit records

- Nurse profiles are verified by an administrator. Assignment requires an active nurse account,
  enrolled second factor, verified profile, accepting visits and a current verified nursing licence.
- Credentials can be submitted by the nurse but only verified or rejected by administrators. A
  verified credential cannot be edited or deleted by the nurse.
- Administrator assignment checks the nurse's weekly availability, time off and existing visit in
  the same date and window. A PostgreSQL advisory lock prevents two assignments racing into the
  same nurse slot.
- Nurses can access only visits assigned to them. Attempts to read another nurse's visit return 404,
  not the record. Patients cannot open nurse endpoints.
- The nurse's patient summary is limited to the visit: recipient name, age, relationship, phone,
  address, access instructions, request notes and booking-consent version. The account holder's
  email, security data and unrelated care records are not exposed.
- Completion needs a visit summary, confirmed patient presence and a granted consent to care.
  Completed and missed visits reject new notes, observations and consent.
- Observations are append-only through the API and use server-side units and plausible ranges. No
  diagnosis, prescribing or triage is produced.
- Patient appointment responses show the nurse name and visit status only. Clinical observations and
  summaries are not returned to the patient in this milestone.

### Payments (M-Pesa through PesaCore)

- The API key and webhook secret are read from the environment only. They are never sent to the
  browser, logged or stored in the database. Paystack is switched off.
- No card data reaches this system. The customer approves an M-Pesa prompt on their phone. We keep
  the reference, the amount, the M-Pesa receipt and the provider status.
- Every amount is calculated on the server in whole shillings, because PesaCore has no decimals for
  KES. A provider reply with a different amount or currency is marked failed and not credited.
- Webhooks are accepted only with a valid `X-MK-Signature` HMAC-SHA256 over the raw body. A bad
  signature returns 401 and writes no state.
- Event keys are unique, so repeated or replayed webhooks are harmless. Paid state is written once,
  with a single ledger row per transaction.
- PesaCore has no refund API. An administrator records a refund with a reason after sending the
  money back from the till or bank account. The transaction, ledger and audit event are written
  together. A hand-recorded refund route refuses gateway rows.
- The gateway is off until a key is configured: initialise answers 503 and never fakes a payment.

### In-app notifications

- Each account reads only its own rows. Another account's notification returns 404.
- Messages are short and deliberately exclude clinical detail, because a phone or shared screen
  may show them.
- The feed is capped at the newest 200 rows per account.

### Email and SMS

- Templates are server-side and may use only allowlisted placeholders. Unknown placeholders are
  rejected, so a careless edit cannot pull a clinical field into a message.
- Clinical notes, observations and summaries are never passed to the messaging layer. SMS text is
  capped at 320 characters, and a message that would exceed it is skipped and logged.
- Content is rendered and stored before delivery, so the delivered words match the audit record.
- Every attempt is written down with its state, attempt count, provider reference and last error.
  Temporary failures retry with backoff up to `MESSAGING_MAX_ATTEMPTS`; permanent refusals stop.
- Account preferences can suppress email, SMS or reminders. In-app notifications remain, so a
  suppressed channel does not hide care information.
- The SMS gateway key is read from the environment only. Without it nothing is sent and the row
  says so; no message is faked. The gateway URL must use HTTPS.
- The call fallback does not dial from the server. The appointment response gives the booking
  owner a `tel:` number for the assigned nurse and the office, in international form. No other
  account can read those numbers, and the nurse's number stays empty until a nurse is assigned.
- Administrators can read the delivery log and retry a message. A sent message cannot be resent by
  the retry action, and dedupe keys stop repeated reminders.
- Email and SMS are service messages about care the person arranged, not marketing. The dashboard
  explains this before the choices are changed.
- A message suppressed by an account preference is never retried. The API refuses the action with
  `409 message_suppressed`, so an opt-out cannot be undone by an administrator by accident.
- Delivery claims use a conditional update and a five-minute lease. No database row lock is held
  during a provider network call, and two workers cannot send the same row together.

### Retention and operations

- `python manage.py purge_expired` deletes expired sessions, spent reset and verification tokens,
  read notifications and finished messages after their configured windows. `--dry-run` reports
  counts first. The command writes an audit event and never touches clinical records, bookings,
  payments or the audit trail.
- `scripts/backup.sh` writes a database dump, a media archive and SHA-256 checksums. `restore.sh`
  requires `RESTORE_CONFIRM=yes` and restores both. Off-site encrypted storage is deployment work.
- `docs/SECURITY-CHECKLIST.md`, `docs/REGULATORY-EVIDENCE.md` and `docs/INCIDENT-RESPONSE.md` record
  the controls, the evidence and the open items. Production sign-off is withheld until the external
  penetration test and deployment items close.

### Location data

- A pin is optional and belongs to the appointment, not the patient profile. It is used for the
  visit address and nurse navigation only.
- A pin is validated against the chosen service area's centre and radius on the server. The client
  cannot widen an area.
- Only the account that owns the appointment, authorised staff and the assigned nurse can read the
  address and pin. Directions links open Google Maps; no coordinates are sent to any other party.

### Application hardening

- Secrets are read from environment variables and are absent from source control.
- Serializer validation on every request; authorisation is checked in the API, never the UI.
- CORS allowlist and CSRF trusted origins.
- Cookies are scoped to the auth path; refresh and logout require a custom header.
- The React client never stores the access token in persistent browser storage.

### Administrative controls

- Every `/operations/*` route requires the `admin` role and an enrolled second factor. Nurses and
  patients receive `403`.
- Account suspension sets `is_active` false, increments `auth_version` (which invalidates live
  access tokens) and revokes every registered session in one transaction.
- An administrator cannot suspend their own account, and administrator accounts cannot be suspended
  from the dashboard.
- A credential can be reviewed once. Nurse verification requires a current, verified nursing
  licence; withdrawing verification immediately removes assignability.
- A payment is recorded by an administrator, never by a client. Refunds cannot exceed the amount
  received and need a reason. Gateway settlement is not trusted yet because it does not exist; the
  ledger is explicitly manual until Milestone 5.
- Complaints can be closed only with a closing note, so the decision is always attributable.
- Every administrative change writes an audit event naming the actor, target and reason where one
  was given.

## OWASP alignment

| Risk | Current treatment |
| --- | --- |
| Broken access control | Role permission classes, object ownership checks on sessions, staff-MFA gate, default authenticated permission. |
| Cryptographic failures | Argon2, HTTPS/HSTS, Fernet-encrypted TOTP secrets, hashed tokens, secure cookies. |
| Injection | Django ORM, DRF serializers, parameterised queries. |
| Insecure design | Consent-first flows, emergency exclusion, no autonomous diagnosis or prescribing. |
| Security misconfiguration | Environment-specific settings; production startup checks; secret manager. |
| Identification failures | MFA for staff, lockouts, strong password policy, session revocation. |
| Logging failures | Append-only audit trail, request IDs, structured application logs. |

## Kenyan regulatory context

Health data is sensitive personal data under the **Data Protection Act, 2019**. The **Office of the
Data Protection Commissioner (ODPC)** is the supervisory authority. The **Digital Health Act, 2023**
established the **Digital Health Agency** and requires assessment of digital health products and
data handling. Nurses are regulated by the **Nursing Council of Kenya**; clinical practice and
facility requirements sit with the relevant health authorities.

Before live deployment, the following must be completed and documented:

1. Register as a data controller/processor with the ODPC and appoint a data protection officer.
2. Complete the Digital Health Agency assessment or certification process applicable to the
   product, and any county health facility licensing.
3. Complete a data protection impact assessment for clinical records, minors, family
   authorisations and cross-border processors.
4. Confirm lawful basis and consent wording with Kenyan healthcare counsel, including consent for
   patients booking on behalf of another person.
5. Confirm professional indemnity, nursing scope-of-practice restrictions and clinical governance
   with the founder's professional advisers.
6. Put processor agreements in place for hosting, SMS, email, payments and backups.
7. Implement a documented breach response and notify the ODPC within the statutory period.
8. Verify nurse credentials against Nursing Council records before activation.
9. Set retention periods for clinical records in line with Kenyan health record rules.

Nothing in this repository constitutes legal advice or a certification claim.

## Clinical safety rules

- No autonomous diagnosis, triage decision, prescribing or dosage advice is implemented.
- Clinical decisions and records must be attributable to a qualified professional; the audit and
  author model is designed for this.
- Emergency symptoms are excluded from ordinary booking. The public site and portal show 999/112
  guidance.
- Visit-level consent is implemented, but clinical governance, procedure records and formal
  amendment versions are not complete. The platform must not be used for live care until those
  controls and the Milestone 7 approvals are in place.

## Required production configuration

- `DJANGO_SECRET_KEY`: at least 50 random characters, stored in a secret manager.
- `JWT_SIGNING_KEY`: separate random value, rotatable with planned re-authentication.
- `MFA_ENCRYPTION_KEY`: Fernet key; back up securely. Loss makes enrolled TOTP devices unreadable.
- `DATABASE_URL` and `REDIS_URL`: TLS endpoints, least-privilege credentials.
- `ALLOWED_HOSTS`, `CORS_ALLOWED_ORIGINS`, `CSRF_TRUSTED_ORIGINS`: exact production domains.
- `BOOKING_WINDOW_CAPACITY`, `BOOKING_HORIZON_DAYS`, `BOOKING_LEAD_HOURS`,
  `BOOKING_CONSENT_VERSION`: operational booking limits. Review capacity with nurse staffing.
- A real mail route: `EMAIL_BACKEND` plus either SMTP values (`EMAIL_HOST`, `EMAIL_PORT`,
  `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`) or `RESEND_API_KEY`, plus
  `DEFAULT_FROM_EMAIL` on a verified sending domain. A missing route stops the process at startup
  (`apps/messaging/health.py`), so console output can never pass for a sent message.
- `SMS_GATEWAY_URL` and `SMS_API_KEY` from the approved SMS provider, with `SMS_SENDER_ID` registered
  for the brand. Rotate the key if it is exposed; without it SMS stays off.
- A running Celery worker and Celery beat for delivery retries and visit reminders.
- `PESACORE_API_KEY` and `PESACORE_WEBHOOK_SECRET`: from the PesaCore dashboard. Set the webhook
  URL to `/api/v1/payments/webhook/pesacore` and confirm settlement details are approved. Rotate
  the key if it is exposed; without it, online payment stays off.
- `PESACORE_REDIRECT_URL`: the exact patient page that receives the payer after the prompt.
- `RESEND_API_KEY` when `EMAIL_BACKEND=apps.messaging.email_backend.ResendEmailBackend` is used
  instead of SMTP.
- `LOG_SHIP_URL` and `LOG_SHIP_TOKEN` for `scripts/ship-logs.sh`.
- `REFRESH_COOKIE_SECURE=true`, `DEBUG=false`.

## Incident response (outline)

1. Detect and record: use audit events, request IDs, platform logs and alerts.
2. Contain: rotate JWT keys and secrets, revoke all sessions, disable affected accounts, isolate
   the deployment.
3. Assess: identify data categories and affected people; involve the DPO and clinical lead.
4. Notify: follow ODPC and contractual timelines; communicate with affected people as required.
5. Recover and review: restore from verified backups, patch the cause, update this document.

## Known gaps to close before live care

- Email ownership verification is implemented, but the sending domain, SPF/DKIM and bounce handling
  are deployment work. No real SMTP server has accepted a message in this workspace.
- Booking consent is a data-sharing and authority consent. Clinical consent is captured in the
  nurse workspace in Milestone 3.
- Encrypted credential documents are implemented, but key rotation and re-encryption are manual.
  An administrator reviews files one at a time; there is no bulk export or virus scan.
- Clinical procedures, formal amendment histories and patient access to clinical records are
  deferred. Closed visit records are immutable in this milestone.
- Assignment, administrative and clinical actions are audited, but there is no independent
  second-person review of completed records yet. Add this in clinical governance and Milestone 7.
- PesaCore checkout is wired and tested with a stubbed provider. It is not exercised against a
  live PesaCore account in this workspace, and no production webhook has been received. Approved
  settlement details and one real small payment are needed before the pilot.
- Email uses the console backend in development. No production SMTP account or Resend key has been
  configured here, so deliverability, bounce handling and suppression lists are unproven. The HTML
  template and the HTTPS backend are ready.
- Log shipping runs as a cron job. Nothing schedules it, and no collector endpoint is provisioned.
- A data-subject request is answered by a person. There is no self-service deletion, because the
  law requires clinical and payment records to be kept.
- SMS is not sent because no gateway key is configured. Delivery receipts from a provider are not
  ingested; the outbox records only whether the provider accepted the message.
- Reminder timing depends on Celery beat. In this workspace tasks run eagerly and no beat process is
  running, so the sweeps were also run by hand.
- A pin is optional, so an address can still be entered without one. Coverage is enforced only when
  a pin is sent and the area has a centre and radius.
- Receipts are shown in the portal with a reference and amounts; there is no downloadable PDF yet.
- MFA recovery-code rotation is available to patients and to staff through the same endpoint; it
  needs the current password and a current code. There is no forced rotation schedule.
- WORM audit storage and alerting are deployment work. JSON logs and a byte-checkpointed shipper
  exist; the incident tabletop found no automated new-country or after-hours download alert.
- Backup scripts exist and a local restore drill passed, but no off-site encrypted backup target is
  provisioned, and no production restore has been exercised.
- An external penetration test is not booked. No third-party security report exists, so production
  sign-off is withheld even though internal critical findings are closed.
- Redis is not present in this local workspace; local caching falls back to process memory.
  Production refuses to start without Redis.
- Single-session logout leaves the current access token valid for up to 15 minutes by design.
  "Sign out all" and password changes revoke immediately.
