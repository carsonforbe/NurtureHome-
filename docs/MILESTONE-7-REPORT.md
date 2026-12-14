# Milestone 7 report — security and regulatory readiness

**Status: complete in the product, with external items open.** Date: 14 December 2026.
Synthetic data only.

Milestone 7 adds email ownership proof, recovery-code rotation, encrypted credential documents, a
retention policy and command, backup and restore scripts, and the security, regulatory and incident
documents. It also closes the findings from the fresh Milestone 6 review that preceded it.

Production sign-off is withheld: one high item (an external penetration test) and several
deployment or legal items stay open. They are listed below without softening.

## Addendum — 14 December 2026: open descriptions made real

A follow-up pass turned three items that were only described into working code, and replaced the
payment provider on instruction.

| Item | What changed | Evidence |
| --- | --- | --- |
| Log shipping | Logs are JSON lines on disk with request IDs, rotated at 20 MB. `scripts/ship-logs.sh` posts new NDJSON lines to an HTTPS collector with a Bearer token and keeps a byte checkpoint, so a failed POST is retried and a rotated file starts again from zero. | Local sink received lines 1–3 exactly once; the checkpoint advanced to byte 24; the second run reported no new lines. |
| Consent and data-subject policy | `docs/CONSENT-AND-DSAR.md` states every consent, the four rights, the 30-day clock, what erasure cannot remove, and what is out of scope. New `apps/privacy` adds `DataSubjectRequest`, a per-account JSON export and administrator answers. | 9 new tests; in the browser a patient sent demand `DSR-261214-5B5E` and downloaded `nurture-data-20261214.json`. |
| Email design | Email is a table-based, inline-styled HTML message in the brand colours, with a details card, a button and a plain-text alternative. Verification and reset emails use the same shell. A Resend HTTPS backend exists for deployments without SMTP. | `send_test_email` rendered the message; the screenshot is `screenshots/email-preview.png`. Not delivered to a real inbox: no mail key exists here. |
| Mail fail-loud and PesaCore contract | Mail has no console fallback: with SMTP and no `EMAIL_HOST`, or Resend and no `RESEND_API_KEY`, the process raises at startup (`apps/messaging/health.py`). `send_test_email` refuses the console and prints the provider message id. The PesaCore client now rejects fractional or out-of-range KES (1 to 1,000,000), rejects a number that is not 254 mobile, sends `redirect_url` only when it is HTTPS, accepts an optional `sha256=` signature prefix, and explains `settlement_required`. | 10 new mail-config tests and 8 contract tests; 231 backend tests pass. Still not delivered: no mail key or PesaCore key exists here. |
| Payment provider | Paystack is switched off and its client removed. M-Pesa collection now uses PesaCore: `POST /api/v1/payments` with a bearer key, a whole-shilling KES amount and the customer's phone; status is read from `GET /api/v1/payments/{id}`; webhooks are checked with `X-MK-Signature` HMAC-SHA256. PesaCore has no refund API, so a refund is sent back by hand and recorded as `manual`. | Payment suite rewritten (18 tests); 213 backend tests pass. Not exercised against a live PesaCore account, because no key exists here. |

## Fresh review of Milestone 6

Five defects were found and fixed before Milestone 7 work started:

| Finding | Fix |
| --- | --- |
| The email/SMS network call ran inside a row lock, holding a transaction open while a provider timed out | Claim with a conditional `UPDATE`, then send outside a transaction |
| A retry could resend a message the account had suppressed, defeating an opt-out | Suppressed rows are not retryable; the API returns `409 message_suppressed`; test added |
| Two seed commands overlapped and the area-centre command was undocumented in places | Centres moved into `seed_catalogue`; `seed_area_locations` deleted; docs corrected |
| The production nginx policy blocked browser geolocation, so "Use my location" failed behind the real proxy | `Permissions-Policy: geolocation=(self)` and a CSP added |
| A stale object could stop a retry from being claimed | Claim no longer depends on the caller's copy; a five-minute lease guards concurrency |

Gaps left open on purpose, and recorded in `MILESTONE-6-REPORT.md`: SMS delivery receipts are not
ingested, there is no bounce or unsubscribe processing, templates are not editable in the Messages
page, and reminder timing is a single window. The retention command now deletes finished messages
after 180 days, which closes the old "no message retention" gap.

## What the milestone adds

### Email confirmation

- Registration and `POST /auth/email/resend` create a signed, single-use link. The database stores
  only a SHA-256 hash and a timestamp; the link carries the user id and a random nonce.
- Links expire after `EMAIL_VERIFICATION_TIMEOUT_SECONDS` (24 hours). A resend replaces the previous
  unused link. A used link is refused.
- An unverified account can still sign in and use care features. The profile shows a "Not confirmed"
  badge and a resend button; `/verify-email` confirms the link and shows a plain result.
- `email_verified` is part of `/auth/me`. Verification writes `auth.email_verified`; sending writes
  `auth.email_verification_sent`.

### Recovery-code rotation

- `POST /auth/mfa/recovery-codes` requires the current password and a current authenticator code.
- All old codes are replaced in one transaction; eight new codes are returned once.
- The Security page has a "Replace recovery codes" form, shows the new set, and offers copy and
  download. The action writes `auth.mfa_recovery_rotated`.

### Encrypted credential documents

- A nurse uploads a PDF, PNG or JPEG (5 MB default). The server sniffs the content, rejects anything
  else, encrypts the bytes with Fernet (`DOCUMENT_ENCRYPTION_KEY`) and writes the file under
  `MEDIA_ROOT`. The database keeps the name, type, size, SHA-256 and storage name.
- Reads go through the API only. The owner uses `/nurses/documents/{id}/download`; an administrator
  uses `/operations/documents/{id}/download`. Both write `document.downloaded`; the administrator
  event records `by: administrator`.
- A document attached to a verified credential cannot be deleted by the nurse (`409 document_locked`).
- The Professional profile page lists files, uploads, opens and removes them. The administrator's
  nurse record lists the files with a download button. No storage path or public URL is exposed.

### Retention

- `python manage.py purge_expired [--dry-run]` deletes expired sessions, spent password-reset and
  email-verification tokens, read notifications and finished messages.
- Windows come from `RETENTION_SESSION_DAYS`, `RETENTION_TOKEN_DAYS`,
  `RETENTION_NOTIFICATION_DAYS` and `RETENTION_MESSAGE_DAYS`.
- Clinical records, bookings, payments, complaints and the audit trail are never touched. Queued
  messages are never purged. The command writes `system.retention_purged` with the counts.

### Backup and restore

- `scripts/backup.sh` writes a custom-format database dump, a media archive and a SHA-256 file.
- `scripts/restore.sh` refuses to run without `RESTORE_CONFIRM=yes`, restores the dump and optionally
  extracts the media archive.
- The scripts read `DATABASE_URL`, `MEDIA_ROOT` and `BACKUP_DIR`; they do not embed credentials.

### Documents written

- `docs/SECURITY-CHECKLIST.md`: controls, evidence, status and the review findings.
- `docs/REGULATORY-EVIDENCE.md`: ODPC and Digital Health Act mapping, data inventory and open legal
  work.
- `docs/INCIDENT-RESPONSE.md`: severity, roles, steps and a recorded tabletop rehearsal.
- `SECURITY.md`, `API.md`, `ARCHITECTURE.md`, `README.md`, `MILESTONES.md` and `.env.example` updated.

## Database changes

| Migration | Change |
| --- | --- |
| `accounts.0002_user_email_verified_at_emailverificationtoken` | `user.email_verified_at`, `emailverificationtoken` |
| `nurses.0002_nursedocument` | `nursedocument` |

No existing row was rewritten. New columns are nullable; both tables are new.

## Endpoints

- `POST /auth/email/verify`, `POST /auth/email/resend`.
- `POST /auth/mfa/recovery-codes`.
- `GET|POST /nurses/documents`, `GET /nurses/documents/{id}/download`,
  `DELETE /nurses/documents/{id}`.
- `GET /operations/documents/{id}/download`; `/operations/nurses/{id}` now includes `documents`.
- See [API](API.md) for bodies and error codes.

## Checks run

- Backend suite: **203 tests pass** (187 before this milestone, 16 new).
- `manage.py check`: clean. `makemigrations --check`: no changes detected.
- OpenAPI: **0 errors, 21 warnings** (operation-id naming only).
- `npm run build`: passes, including the PWA service worker.
- Browser, patient: profile showed "Not confirmed" with a resend button; an emailed link opened
  `/verify-email` and the page said "Your email is confirmed."; the database `email_verified_at` was
  set.
- Browser, nurse: uploaded a 64-byte PDF from the professional profile. The stored file did not start
  with `%PDF`, the row recorded 64 bytes and `application/pdf`, and "Open" wrote
  `document.downloaded`.
- Browser, administrator: the nurse record listed the file; Download returned it and wrote a second
  `document.downloaded` with `by: administrator`.
- Browser, administrator: "Replace recovery codes" with the password and a live TOTP created eight
  new codes, and `auth.mfa_recovery_rotated` named the administrator.
- Backup drill: the script wrote a 179 KB dump, a media archive and a checksum file;
  `pg_restore --list` read the dump. A restore into a scratch database produced 6 users and 1
  document and extracted the media archive. The scratch database was dropped afterwards.

## Not verified by hand

- A real SMTP delivery or a real SMS. No SMTP server or SMS gateway key exists here; tests use the
  locmem mail backend and a stubbed gateway.
- A production backup target, encryption at the storage provider, or a restore on a different host.
- Key rotation for `DOCUMENT_ENCRYPTION_KEY`. No re-encryption tool exists.
- An external penetration test. No third-party report exists.
- Log shipping, alerting and WORM audit storage. These are deployment tasks.
- ODPC registration and the Digital Health Agency filing. These are legal and commercial tasks.

## Outstanding issues and limits

- **High, open:** external penetration test and remediation. Production sign-off waits for it.
- Encryption keys are single-version. Rotating `DOCUMENT_ENCRYPTION_KEY` currently makes old
  documents unreadable; a re-encryption command is needed before rotation.
- There is no virus scan on upload, no image re-encoding and no bulk export for reviewers.
- Email confirmation does not gate any feature. This is deliberate, so a mail outage cannot lock a
  patient out of their own care, but it means an unconfirmed address still receives messages.
- Retention covers operational rows only. Clinical and financial retention need a written schedule
  and legal review before live use.
- Administrators can download any credential file. There is no two-person approval and no download
  watermark.
- Backup scripts are tested locally; off-site storage, encryption and a scheduled job are not
  provisioned.
- Alerting for a new-country login or an after-hours download is not implemented (found in the
  tabletop).
- A data-subject request is answered by a person; there is no self-service deletion, because the
  law requires clinical and payment records to be kept.
- Log shipping needs a collector endpoint and a cron entry. Neither is provisioned here.
- SMTP, Resend, SMS and Celery remain unproven in a running stack, as in Milestone 6.
- PesaCore settlement details must be approved before KES can be collected. No live prompt, webhook
  or refund has been seen.

## Deployment steps

1. Set `DOCUMENT_ENCRYPTION_KEY` to a new Fernet key, separate from `MFA_ENCRYPTION_KEY`. Back both
   up in the secret manager. Losing the document key loses every uploaded file.
2. Set `EMAIL_VERIFICATION_TIMEOUT_SECONDS` (default 86400) and confirm `DEFAULT_FROM_EMAIL` and the
   sending domain (SPF, DKIM, DMARC).
3. Set the retention windows and schedule `python manage.py purge_expired` daily. Run it once with
   `--dry-run` first.
4. Schedule `scripts/backup.sh` with `DATABASE_URL`, `MEDIA_ROOT` and an encrypted off-site
   `BACKUP_DIR`. Run one restore into a scratch database each quarter.
5. Configure log shipping and alerts: authentication failures, 5xx rate, message backlog, new-country
   login and after-hours document download.
6. Book the external penetration test against staging, then close critical and high findings.
7. File the ODPC registration and Digital Health Agency assessment, and sign processor agreements.
8. Re-run `pytest`, `manage.py check`, the schema check and the frontend build before the pilot.

## Next milestone

Milestone 8 is pilot deployment and launch. Do not start it without instruction.
