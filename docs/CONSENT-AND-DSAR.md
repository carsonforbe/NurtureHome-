# Consent and data-subject request policy

Version 1.0 · 14 December 2026 · Synthetic data only in this build. Legal review is required
before live care. This policy is the written rule the product implements; the code references are
evidence, not a substitute for the signed policy.

## 1. What we ask consent for

| Consent | When it is taken | Where it is stored | What it covers |
| --- | --- | --- | --- |
| Authority to arrange care | When a patient or family member books | `bookings.Appointment.consent_confirmed_at` and `consent_version` | The account holder may arrange care for the named person |
| Sharing with the assigned nurse | Same booking step | Same fields; `consent_to_share` must be true | The nurse may see the visit-scoped summary: name, age, address, access notes and request notes |
| Clinical consent to care | At the visit, by the nurse | `visits.VisitConsent` with kind, method, who granted it and the time | Examination and care during that visit |
| Email and SMS updates | Account registration, changed in Profile | `notifications.NotificationPreference` | Service messages, not marketing |

Rules:

1. Consent is specific, informed and recorded with a time and a version. A booking cannot be
   created without the two booking consents.
2. Withdrawing a messaging consent stops new messages. Rows already queued as suppressed are never
   retried.
3. Clinical consent is captured per visit. A completed visit cannot have its consent changed.
4. Consent text changes get a new `BOOKING_CONSENT_VERSION`. Old appointments keep the version they
   were booked under.
5. No marketing is sent through this platform.

## 2. Your rights and how to use them

A signed-in account can open **Privacy** in the portal.

| Right | Route | What happens |
| --- | --- | --- |
| Copy of my data | `GET /api/v1/privacy/export` or the download button | A JSON file with the account, care circle, appointments, visits, payments, consent versions and counts. Audit event `privacy.data_exported`. |
| Correction | `POST /api/v1/privacy/requests` with `request_type: correction` | A reference is issued and an answer is due within 30 days. |
| Erasure | `POST /api/v1/privacy/requests` with `request_type: erasure` | Reviewed by a person. We remove what we may and say in writing what must stay. |
| Any other request | Same route with details | Logged, answered and audited. |

Rules:

1. One open request per account at a time (`409 request_already_open`). This stops duplicate work
   and keeps the 30-day clock clear.
2. Every request gets a reference (`DSR-…`) and a `due_at` 30 days after receipt.
3. An answer that completes or refuses a request must carry a written note. The note is shown to
   the account holder.
4. Every request and answer writes an audit event with the actor.
5. Staff answer requests through the Django admin or the operations API. The route is restricted
   to the administrator role.

## 3. What erasure cannot remove

Kenyan law requires health and financial records to be kept for a set period. An erasure request
therefore cannot delete:

- visit records, observations and clinical consent,
- appointment and payment records, or
- the audit trail.

The written answer must say which records stay and why. Optional data, such as marketing
preferences and unused tokens, is removed or already expires under the retention command.

## 4. Retention

`python manage.py purge_expired --dry-run` reports what would go. It deletes only expired sessions,
spent password-reset and email-verification tokens, read notifications and finished messages.
Clinical records, bookings, payments, data-subject requests and audit events are never purged by
that command. A written clinical retention schedule and legal review are still open.

## 5. Out of scope in this milestone

These are recorded as out of scope, not silently missing:

- A self-service account deletion button. Erasure needs a human review because of the legal
  retention duty.
- Automated identity checks for a request from a person who cannot sign in. Staff verify identity
  by phone and record the method in the answer note.
- A public request form for people without an account. Until it exists, the office takes the
  request by phone or email and logs it as a complaint or a data request by hand.
- Bulk export for a regulator or court order. The per-account export and the audit trail are the
  evidence base.

## 6. Review

Review this policy every 12 months, after a breach, and after any change to the data inventory in
`REGULATORY-EVIDENCE.md`. The DPO signs each version.
