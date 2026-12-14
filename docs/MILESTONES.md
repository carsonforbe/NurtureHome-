# Delivery milestones

Each milestone ends with a written report covering functionality, files, database changes,
endpoints, test results, outstanding issues, deployment instructions and the next milestone.
A milestone is complete only when its automated checks pass.

## 1. Foundation and authentication — complete

Repository scaffold, environment settings, PostgreSQL, Redis/Celery configuration, custom user and
roles, JWT + session registry, TOTP MFA with recovery codes, password reset, append-only audit,
RBAC primitives, health check, CI, containers, React PWA shell, premium landing page, auth screens,
security centre and profile. See [MILESTONE-1-REPORT](MILESTONE-1-REPORT.md).

## 2. Public website and patient application — complete

Live services catalogue with pricing, Nairobi service areas, patient profile, care circle with
recorded family authorisation, booking availability, price snapshots, consent, appointment history
and cancellation. Payments are deliberately deferred to milestone 5; requests are labelled
`requested`, never paid. See [MILESTONE-2-REPORT](MILESTONE-2-REPORT.md).

Acceptance met: a patient can request a service end-to-end with validated location, explicit price
and consent; family authorisation is enforced server-side; prices cannot be set by the client.

## 3. Nurse workspace — complete

Nurse professional profiles and credential records, weekly availability and time off, administrator
assignment of requested visits, visit-specific authorised patient summaries, visit status
transitions, clinical observations with plausibility checks, consent capture, completion and missed
visits. Completion closes the clinical record. See [MILESTONE-3-REPORT](MILESTONE-3-REPORT.md).

Acceptance met: an administrator assigned a real requested visit, and the assigned nurse recorded
consent and observations, completed the visit and the patient saw the nurse and status. Every
clinical entry is attributable and audit events link assignment, consent, observation and status
changes. Clinical procedures and formal amendment versions are deferred.

## 4. Administration dashboard — complete

Customer and nurse management, credential verification, booking assignment and oversight, service
and price management, payment and refund operations, complaint intake and triage, service coverage
and operational reports. Acceptance: every administrative action enforces role permissions and
writes an audit event. See [MILESTONE-4-REPORT](MILESTONE-4-REPORT.md).

Acceptance met: an administrator rescheduled a requested visit, recorded and part-refunded a
payment, logged and triaged a complaint, and saw the operations report update. Notifications are a
Milestone 6 item, so the dashboard has no notification queue yet.

## 5. Online payments and in-app notifications — complete

An online payment request for the unpaid balance of an appointment, HMAC-verified webhooks, a signed
verify call, idempotent events, transaction states, failure and abandonment handling, administrator
reconciliation, refunds and receipts. Delivered with Paystack, then replaced by PesaCore M-Pesa in
Milestone 7; Paystack is switched off. In-app notifications were also wired in this milestone. See
[MILESTONE-5-REPORT](MILESTONE-5-REPORT.md).

Acceptance met: transaction state is written only from a payload that passed the webhook HMAC or
an authenticated verify call, and the amount and currency must match. A repeated webhook changes
nothing. Verification and reconciliation write one ledger entry per paid transaction. The gateway
is off (HTTP 503) until a secret key is configured.

## 6. Email, SMS and location services — complete

Email/SMS templates and queues, booking confirmations, reminders, nurse assignment notices,
notification preferences, location capture and navigation support, service-area rules. The in-app
notification channel was delivered early with Milestone 5. See
[MILESTONE-6-REPORT](MILESTONE-6-REPORT.md).

Acceptance met: every email and SMS attempt is stored with its state and error, temporary failures
retry with backoff up to a limit, and clinical text is never placed in a template or message.
Preferences block channels and reminders before sending. A pin is checked against the area radius,
and the assigned nurse gets a directions link. SMS stays skipped, not faked, until a gateway key is
set.

## 7. Security and regulatory readiness — complete with open deployment items

Email verification, MFA recovery-code rotation, encrypted document storage, backup and restore
scripts, retention policy and command, security checklist, ODPC and Digital Health Agency evidence,
and an incident response plan with a tabletop rehearsal. See
[MILESTONE-7-REPORT](MILESTONE-7-REPORT.md).

Acceptance met in part: every internal critical finding is closed and the engineering checklist is
signed. One high item stays open — an external penetration test — plus deployment items (log
shipping, alerting, processor contracts, ODPC registration), so production sign-off is withheld.

## 8. Pilot deployment and launch

Staging verification with synthetic data, production hardening, controlled pilot with a small
cohort, clinical governance sign-off, monitoring and support runbook, go/no-go review. Acceptance:
pilot operates with real users under approved policies, with rollback and escalation tested.
