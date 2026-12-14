# Security checklist — Milestone 7

Scope: the Nurture Homecare API, PWA, data stores and operational procedures. This is an internal
engineering checklist, not an external audit. It records the control, the evidence and the status.
Status values: **Done** (implemented and tested here), **Deployment** (code ready, needs production
configuration or a third party), **Open** (not closed).

Sign-off rule: Milestone 7 acceptance needs every critical and high item closed and the checklist
signed. External penetration testing is still **Open**, so production sign-off is withheld.

## Identity and access

| # | Control | Evidence | Status |
| --- | --- | --- | --- |
| A1 | Email ownership is proven before an address is trusted | Signed, hashed, single-use token; 24-hour lifetime; old links replaced on resend; `apps/accounts/verification.py`; tests in `test_security_ready.py` | Done |
| A2 | Email confirmation is not a login gate that locks people out of their own care | Unverified accounts can sign in; a banner offers a new link; `email_verified` is shown in `/auth/me` | Done |
| A3 | MFA recovery codes can be rotated without disabling MFA | `POST /auth/mfa/recovery-codes`, password + current code, replaces all codes atomically, audit event | Done |
| A4 | Recovery codes and reset tokens are stored only as hashes | Argon2 for recovery codes; SHA-256 for single-use links | Done |
| A5 | Staff cannot remove MFA | Server-side role rule; patients only | Done |
| A6 | Access tokens die after password change, MFA change or sign-out-all | `auth_version` check in the authentication class | Done |
| A7 | Refresh cookies are `HttpOnly`, `SameSite=Strict`, path-scoped, secure in production | Settings; browser dev uses `Secure=false` only in DEBUG | Done |
| A8 | Brute force and enumeration are limited | Scoped throttles on login, MFA, reset and email verify/resend; uniform reset response | Done |

## Data protection

| # | Control | Evidence | Status |
| --- | --- | --- | --- |
| D1 | Credential files are encrypted before they reach storage | Fernet in `apps/nurses/documents.py`; test asserts the stored bytes do not start with `%PDF` | Done |
| D2 | Upload type is decided by content, not by the client's filename or header | Magic-byte sniffing allows PDF, PNG, JPEG only | Done |
| D3 | Upload size is capped | `DOCUMENT_MAX_BYTES` default 5 MB, checked server-side | Done |
| D4 | Files are served only through authorised API responses | No public media URL; nurse owns the file; administrators use a separate route; both write audit events | Done |
| D5 | A file attached to a verified credential cannot be deleted by the nurse | `409 document_locked` | Done |
| D6 | Documents are excluded from the Django admin edit form | `NurseDocumentAdmin` is read-only and cannot add | Done |
| D7 | Retention removes only operational records | `purge_expired` deletes expired sessions, spent tokens, read notifications and finished messages; never bookings, payments, visits or audit | Done |
| D8 | Retention has a dry run and an audit record | `--dry-run`; `system.retention_purged` event with counts | Done |
| D9 | Encryption keys are separate and external | `DOCUMENT_ENCRYPTION_KEY` and `MFA_ENCRYPTION_KEY` come from the environment; no key in source | Deployment |
| D10 | Key rotation and re-encryption procedure | Not automated; documented as a manual procedure in `DEPLOYMENT.md` | Open (medium) |
| D11 | Backups are encrypted and off-site | Scripts produce a dump, media archive and checksums; storage target and encryption are the operator's | Deployment |
| D12 | Restore is rehearsed | `scripts/restore.sh` requires explicit confirmation; a local restore drill is recorded in the M7 report | Done (local) |
| D13 | A person can get a copy of their data without asking staff | `GET /privacy/export` returns a JSON file; the Privacy page downloads it; `privacy.data_exported` is audited | Done |
| D14 | Data-subject requests have a clock and a written answer | `DataSubjectRequest` with a 30-day `due_at`; an answer needs a note; tested in `apps/privacy/tests` | Done |
| D15 | Erasure does not break the legal retention duty | Erasure is reviewed by a person; clinical, payment and audit rows stay; policy in `CONSENT-AND-DSAR.md` | Done |
| D16 | Email looks like the brand and has a plain-text fallback | Table-based HTML with inline styles and a text alternative; `apps/messaging/email.py` | Done |

## Messaging and location (Milestone 6 follow-up)

| # | Control | Evidence | Status |
| --- | --- | --- | --- |
| M1 | No database lock is held during a provider network call | Claim is a conditional `UPDATE` with a five-minute lease, then send outside a transaction | Done |
| M2 | Two workers cannot send the same message together | Lease on `next_attempt_at`; the loser's claim matches no row | Done |
| M3 | A suppressed (opted-out) message is never retried | `is_retryable` excludes it; the API answers `409 message_suppressed`; test covers it | Done |
| M4 | SMS text never contains clinical detail | Allowlisted placeholders only; 320-character cap; sensitive-note test | Done |
| M5 | Geolocation is allowed by the browser policy | `Permissions-Policy: geolocation=(self)` in `nginx.conf` | Done |
| M6 | Content Security Policy is sent in production | CSP in `nginx.conf` | Done |
| M7 | SMS delivery receipts are ingested | Not implemented; the log records provider acceptance only | Open (low) |

## Operations

| # | Control | Evidence | Status |
| --- | --- | --- | --- |
| O1 | Every administrative action is attributable | Append-only audit events with actor, target, reason | Done |
| O2 | Administrators review credential files through the API | `/operations/nurses/{id}` lists documents; `/operations/documents/{id}/download` returns the decrypted file and writes an audit event | Done |
| O3 | Logs carry request IDs and are shipped off the host | JSON lines in `LOG_FILE` with request IDs; `scripts/ship-logs.sh` keeps a byte checkpoint and retries unshipped lines; no collector is provisioned | Deployment |
| O4 | Alerts exist for auth failures, 5xx and queue backlog | Dashboards and alert rules are not provisioned | Open (medium) |
| O5 | Dependency and image scanning runs in CI | Not enabled in this workspace | Open (medium) |
| O6 | External penetration test completed and findings closed | Not booked; no external report exists | Open (high) |
| O7 | Payment confirmation cannot be forged | PesaCore `X-MK-Signature` HMAC-SHA256 over the raw body; bad signature returns 401 and writes nothing; amount and currency checked | Done |
| O8 | A refund cannot pretend the provider accepted it | PesaCore has no refund API; the record is marked `manual`, the audit event says `payment.refunded_manually` | Done |

## Findings from the fresh review

| Finding | Severity | Resolution |
| --- | --- | --- |
| SMS/email provider call ran inside a row lock, holding a transaction open during network waits | Medium | Closed: conditional claim with a lease, send outside the lock |
| Retry action could resend a message the account had suppressed, defeating an opt-out | High | Closed: suppressed rows are not retryable; API returns 409; test added |
| Two seed commands overlapped and the area-centre command was undocumented in places | Low | Closed: centres moved into `seed_catalogue`; old command deleted; docs corrected |
| Production nginx blocked the browser geolocation API, so "Use my location" failed behind the real proxy | Medium | Closed: `geolocation=(self)` and a CSP added |
| Stale object state could stop a retry from being claimed | Low | Closed: the claim no longer depends on the caller's copy; lease guards concurrency |

## Sign-off

- Engineering review: complete on 14 December 2026.
- Critical findings open: **0**. High findings open: **1** (external penetration test, O6).
- Therefore the security checklist is **not signed for production**. Internal controls are signed;
  the external test and the deployment items must close before live clinical use.

Signed: engineering (Freebuff session), 14 December 2026. Clinical and legal sign-off are separate
and not claimed.
