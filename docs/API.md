# API reference

Base path: `/api/v1`. JSON only. Machine-readable schema:
[`backend/docs/openapi.yaml`](../backend/docs/openapi.yaml) and Swagger UI at `/api/docs/`.

## Authentication

Authenticated requests use `Authorization: Bearer <access token>`. Access tokens last 15 minutes.
The refresh token is an `HttpOnly` cookie set at sign-in. Cookie endpoints require
`X-Requested-With: XMLHttpRequest`.

Error responses use the envelope described in [ARCHITECTURE](ARCHITECTURE.md#error-contract).

### Pagination

List routes that can grow return a page envelope instead of a bare array:

```json
{ "count": 41, "page": 1, "page_size": 20, "pages": 3, "next": 2, "previous": null, "results": [] }
```

Use `page` and `page_size` (maximum 100). The operations lists, the credential queue and the
gateway transaction list use this shape. Smaller lists such as services and nurses return an array.

### Public endpoints

| Method | Path | Body | Result |
| --- | --- | --- | --- |
| GET | `/health` | – | Service, database and cache status. `200` healthy, `503` degraded. |
| POST | `/auth/register` | `email`, `full_name`, `phone`, `password`, `accepted_terms` | `201` patient account, access token, refresh cookie. Audit event. |
| POST | `/auth/login` | `email`, `password` | `200` access token and refresh cookie; or `mfa_required` with a short-lived token. |
| POST | `/auth/mfa/verify` | `mfa_token`, `code` (TOTP or recovery code) | `200` access token and refresh cookie. |
| POST | `/auth/refresh` | – (refresh cookie) | `200` new access token, rotated refresh cookie. Reuse revokes the session. |
| POST | `/auth/logout` | – (refresh cookie) | `204`, blacklists the refresh token, revokes the session family. |
| POST | `/auth/password/reset/request` | `email` | `202` generic message. Sends a one-hour, one-use reset link when the account exists. |
| POST | `/auth/password/reset/confirm` | `token`, `new_password` | `204`; revokes all sessions. |

### Second-factor enrolment

| Method | Path | Auth | Body | Result |
| --- | --- | --- | --- | --- |
| POST | `/auth/mfa/setup` | Setup token or access token | – | TOTP secret, `otpauth_uri`, issuer, account. |
| POST | `/auth/mfa/activate` | Setup token or access token in body | `mfa_token`, `code` | Recovery codes; if called with a setup token, also returns access token and cookie. |
| POST | `/auth/mfa/disable` | Bearer access token | `password`, `code` | `204`; patients only. Staff keep MFA. Revokes all sessions. |
| POST | `/auth/mfa/recovery-codes` | Bearer access token | `password`, `code` | `200` with a new list of eight codes. Every old code stops working. Audit event `auth.mfa_recovery_rotated`. |

### Email confirmation

| Method | Path | Auth | Body | Result |
| --- | --- | --- | --- | --- |
| POST | `/auth/email/verify` | none | `token` from the emailed link | `{verified: true, email}`. `400 invalid_verification_token` for a used, expired or unknown link. |
| POST | `/auth/email/resend` | Bearer access token | – | `202` and a new link; the previous unused link stops working. Already confirmed: `200` with `email_verified: true`. |

### Account and sessions

| Method | Path | Body | Result |
| --- | --- | --- | --- |
| GET | `/auth/me` | – | Current user profile, including `email_verified`. |
| PATCH | `/auth/me` | `full_name` and/or `phone` | Updated profile. Phone is normalised to E.164 (`+254...`). |
| POST | `/auth/logout-all` | – | `204`; revokes all sessions and invalidates all access tokens. |
| POST | `/auth/password/change` | `current_password`, `new_password` | `204`; revokes all sessions and invalidates all access tokens. |
| GET | `/auth/sessions` | – | Active sessions for the current user, with `current` flag. |
| POST | `/auth/sessions/{id}/revoke` | – | `204`; revokes that session family. |

### Catalogue and coverage (public)

| Method | Path | Result |
| --- | --- | --- |
| GET | `/catalogue/services` | Active services with category, description, duration and `price_kes`. Optional `category` filter. |
| GET | `/catalogue/services/{slug}` | One active service. Inactive services return 404. |
| GET | `/catalogue/service-areas` | Active Nairobi areas with travel fee. |

### Patient profile and care circle

| Method | Path | Body | Result |
| --- | --- | --- | --- |
| GET | `/patients/profile` | – | Profile and emergency contact details. |
| PATCH | `/patients/profile` | `date_of_birth`, `preferred_language`, `emergency_contact_name`, `emergency_contact_phone` | Updated profile. |
| GET | `/patients/recipients` | – | Self record and family recipients. |
| POST | `/patients/recipients` | `full_name`, `relationship`, `date_of_birth`, `phone`, `authorisation_note`, `consent_to_care` | `201`. A family recipient requires a note of at least 10 characters and explicit consent. |
| GET | `/patients/recipients/{id}` | – | One recipient owned by the account. |
| PATCH | `/patients/recipients/{id}` | name, date of birth, phone | Updated recipient. The self record cannot change relationship. |
| DELETE | `/patients/recipients/{id}` | – | `204`, or `400 recipient_has_appointments`. Self record cannot be removed. |

### Bookings

| Method | Path | Body/query | Result |
| --- | --- | --- | --- |
| GET | `/bookings/availability` | `date_from`, `date_to` (optional) | Open days and windows with remaining capacity. Monday–Saturday, 14-day horizon, 4-hour lead time. |
| GET | `/bookings/` | `status` (optional) | Current user's appointments. |
| POST | `/bookings/` | `service`, `recipient_id`, `area_id`, address fields, optional `latitude` and `longitude`, `contact_phone`, `scheduled_date`, `time_window`, `patient_notes`, `consent_to_care`, `consent_to_share` | `201` with server-calculated price, unique `reference` and a `navigation_url`. A pin outside the area radius returns `400`. `409 slot_full` when a window is full. |
| GET | `/bookings/{reference}` | – | Owner-only appointment detail. |
| POST | `/bookings/{reference}/cancel` | `reason` | Cancels a requested or confirmed visit; `409` if it cannot be cancelled. |

Bookings are created with status `requested`. An administrator assigns a nurse, which moves the
visit to `confirmed` and creates the clinical visit record. Payment is started from the payments
routes below; there is no client-side payment confirmation. Patient appointment responses include
`nurse_name`, `nurse_phone`, `office_phone`, `visit_status` and `visit_status_label`, but never
clinical observations or summaries. `nurse_phone` is the assigned nurse's number in international
form for a `tel:` link, and is empty until a nurse is assigned. Both numbers are for the call
fallback: a patient can call the nurse or the office from their own phone when a text message does
not arrive. The app does not place calls.

### Online payments (patient)

All routes require the `patient` role and act only on the caller's own appointments. PesaCore
carries an M-Pesa request to the phone. The money settles to the Nurture Homecare till or bank
account; no card data reaches this system.

| Method | Path | Body/query | Result |
| --- | --- | --- | --- |
| POST | `/payments/initialize` | `appointment_reference` | `201` with `reference`, `amount_kes`, `payer_phone`, `authorization_url` (checkout link) and `provider_payment_id`. Uses the unpaid balance. `503 gateway_unconfigured` when no key is set; `409` when the visit is cancelled or already paid; `400 phone_required` without a valid M-Pesa number; `400 amount_not_whole_shillings` when the balance has cents. PesaCore takes whole KES from 1 to 1,000,000, so a larger balance is refused. The number must be a Kenyan mobile number; it is sent as `2547XXXXXXXX` or `2541XXXXXXXX`. |
| GET | `/payments/` | `appointment` (optional reference) | Up to 100 of the caller's transactions, newest first, with status, M-Pesa receipt and refunds. |
| GET | `/payments/{reference}` | – | One transaction owned by the caller. |
| POST | `/payments/{reference}/verify` | – | Reads the status from PesaCore, stores it and returns the transaction. Idempotent. |
| POST | `/payments/webhook/pesacore` | PesaCore payment JSON | Public. Verified with the `X-MK-Signature` HMAC-SHA256 of the raw body. `401` on a bad signature. Repeated events are harmless and return `200`. |

A successful payment writes one ledger entry with method `pesacore` and the M-Pesa receipt as the
receipt number. The amount and currency in the provider reply must match the request, or the
transaction is marked failed and nothing is credited. The webhook is the flat PesaCore object
(`id`, `status`, `amount`, `currency`, `receipt`, `reference`); `status` must be `paid` for money
to be recorded. `accepted` and `sent` keep the payment pending. A missing or bad signature returns
`401`.

### Nurse profile and schedule

All routes require a nurse account with an active second factor.

| Method | Path | Body | Result |
| --- | --- | --- | --- |
| GET | `/nurses/profile` | – | Professional profile, verification state and `assignability_reason`. |
| PATCH | `/nurses/profile` | `registration_number`, `license_expiry`, `qualifications`, `specialities`, `years_experience`, `bio`, `is_accepting_visits` | Updated profile. Verification fields are read-only. |
| GET | `/nurses/credentials` | – | Credentials owned by the nurse. |
| POST | `/nurses/credentials` | `kind`, `title`, `reference_number`, `issuer`, `issued_on`, `expires_on` | `201` pending credential. |
| PATCH | `/nurses/credentials/{id}` | Same fields | Pending or rejected credential only. Verified records are locked. |
| DELETE | `/nurses/credentials/{id}` | – | `204`; `409 credential_locked` for verified records. |
| GET | `/nurses/availability` | – | Weekly windows for the current nurse. |
| PUT | `/nurses/availability` | `slots`: list of `weekday` (0–5), `start_time`, `end_time` | Replaces the weekly schedule. Overlaps and Sunday are rejected. |
| GET | `/nurses/time-off` | – | Recorded time off. |
| POST | `/nurses/time-off` | `start_date`, `end_date`, `reason` | `201`. Starts today or later; 120 days maximum. |
| DELETE | `/nurses/time-off/{id}` | – | `204`. |
| GET | `/nurses/schedule` | `date_from`, `date_to` (optional) | Profile, availability, time off and own visits for up to 31 days. |
| GET | `/nurses/documents` | – | The nurse's encrypted credential files. Metadata only. |
| POST | `/nurses/documents` | Multipart `file`; optional `credential_id` | `201`. PDF, PNG or JPEG up to 5 MB, detected by content. Encrypted at rest. |
| GET | `/nurses/documents/{id}/download` | – | Decrypted file with `Content-Disposition`. Another nurse gets 404. Audit event `document.downloaded`. |
| DELETE | `/nurses/documents/{id}` | – | `204`; `409 document_locked` when the file belongs to a verified credential. |

### Nurse visits

| Method | Path | Body | Result |
| --- | --- | --- | --- |
| GET | `/nurse/visits` | – | The signed-in nurse's visits only, newest first. |
| GET | `/nurse/visits/{reference}` | – | Authorised patient summary, appointment logistics, observations and consents. Other nurses receive 404. |
| PATCH | `/nurse/visits/{reference}/notes` | `summary`, `patient_present` | Saves notes before completion. Closed visits are rejected. |
| POST | `/nurse/visits/{reference}/status` | `status` (`en_route`, `in_progress`, `completed`, `missed`), `summary`, `patient_present`, `missed_reason` | Enforces the status flow. Completion needs a 20-character summary, the patient present and a granted consent to care. |
| GET | `/nurse/visits/{reference}/observations` | – | Observations for the visit. |
| POST | `/nurse/visits/{reference}/observations` | `observations`: 1–20 items with `kind`, `value`, `notes` | `201`. Numerical readings outside plausible ranges are rejected. Units are set by the server. |
| GET | `/nurse/visits/{reference}/consent` | – | Consent records for the visit. |
| POST | `/nurse/visits/{reference}/consent` | `kind` (`treatment`, `data_sharing`), `granted`, `method`, `granted_by_name`, `relationship`, `note` | `201`. One record per kind; duplicate returns 409. |

Observation kinds: `temperature`, `pulse`, `respiration`, `oxygen_saturation`, `systolic_bp`,
`diastolic_bp`, `blood_glucose`, `weight`, `note`. Closed visits reject new observations and
consents.

### Operations (administrator)

Every route requires the `admin` role and an enrolled second factor. Each change writes an audit
event.

| Method | Path | Body/query | Result |
| --- | --- | --- | --- |
| GET | `/operations/appointments` | `status` (`active` for requested and confirmed), `date`, `date_from`, `date_to`, `nurse`, `search`, `unassigned=true`, `page`, `page_size` | Paginated appointments with recipient, owner, nurse and visit status. |
| POST | `/operations/appointments/{reference}/assign` | `nurse_id` | Assigns or reassigns before the visit starts. Checks verification, licence, availability, time off, double booking and an advisory lock. |
| POST | `/operations/appointments/{reference}/cancel` | `reason` (5–300 characters) | Cancels on behalf of the business. Refused once a visit has started. Linked visit becomes `missed`. |
| POST | `/operations/appointments/{reference}/reschedule` | `scheduled_date`, `time_window` | Moves an active appointment. Rejects invalid dates and an unavailable assigned nurse. |

#### Nurse records and credentials

| Method | Path | Body/query | Result |
| --- | --- | --- | --- |
| GET | `/operations/nurses` | `search`, `assignable=true`, `pending_verification=true` (optional) | Nurse profiles with verification, licence, pending credential count and assignability reason. |
| GET | `/operations/nurses/{profile_id}` | – | Profile, credentials, documents, weekly availability and time off. |
| GET | `/operations/documents/{id}/download` | – | Decrypted credential file for review. Writes `document.downloaded` with the administrator as actor. |
| POST | `/operations/nurses/{profile_id}/verification` | `note` (optional) | Approves a profile. Requires a current verified nursing licence. |
| DELETE | `/operations/nurses/{profile_id}/verification` | – | Withdraws verification. |
| GET | `/operations/credentials` | `status` (`pending` by default, or `verified`, `rejected`, `all`), `page`, `page_size` | Paginated credential review queue with nurse name and email. |
| POST | `/operations/credentials/{id}/review` | Query `decision=verify\|reject`; body `note` | Reviews a pending credential once. |
| POST | `/operations/nurses/{user_id}/suspend` | `reason` (optional) | Suspends the account, ends every session and blocks assignment. |
| DELETE | `/operations/nurses/{user_id}/restore` | – | Restores the account. |

#### Customers

| Method | Path | Body/query | Result |
| --- | --- | --- | --- |
| GET | `/operations/customers` | `search`, `state` (`active`, `suspended`), `page`, `page_size` | Paginated patient accounts with visit counts and net amount paid. |
| GET | `/operations/customers/{user_id}` | – | Customer summary with the last 20 appointments and payments. |
| POST | `/operations/customers/{user_id}/suspend` | `reason` (optional) | Suspends the account and revokes its sessions. |
| DELETE | `/operations/customers/{user_id}/restore` | – | Restores the account. |

#### Services and coverage

| Method | Path | Body | Result |
| --- | --- | --- | --- |
| GET | `/operations/services` | – | Every service, including paused ones, with booking count. |
| POST | `/operations/services` | `name`, `category`, `summary`, `description`, `duration_minutes`, `price_kes`, `preparation`, `is_active`, `sort_order` | `201`. Slug is generated and kept stable. Price must be above zero; duration 15–480 minutes. |
| PATCH | `/operations/services/{id}` | any editable field | Updates the service. Existing bookings keep their snapshotted price. |
| GET | `/operations/areas` | – | Every service area with booking count. |
| POST | `/operations/areas` | `name`, `sub_county`, `delivery_fee_kes`, `is_active`, `notes` | `201`. Fee cannot be negative. |
| PATCH | `/operations/areas/{id}` | any editable field | Updates the area, including pausing it. |

#### Complaints

| Method | Path | Body/query | Result |
| --- | --- | --- | --- |
| GET | `/operations/complaints` | `status` (`open` or a status), `page`, `page_size` | Paginated complaints, newest first. |
| POST | `/operations/complaints` | `raised_by_name`, `raised_by_email`, `raised_by_phone`, `category`, `subject`, `details`, `appointment_reference` | `201`. Links the account by email and the visit by reference when given. |
| POST | `/operations/complaints/{id}/status` | `status`, `note` | Moves `new` → `in_review` → `resolved` or `dismissed`. A closing note is required. |

#### Payments (ledger and M-Pesa gateway)

| Method | Path | Body/query | Result |
| --- | --- | --- | --- |
| GET | `/operations/payments` | `status`, `method`, `page`, `page_size` | Paginated ledger rows with refund state. |
| POST | `/operations/payments` | `appointment_reference`, `amount_kes`, `method`, `receipt_number`, `received_on` | `201`. Refused for cancelled appointments. Methods are `cash`, `bank_transfer` and `mpesa_manual`. Online money arrives through PesaCore instead. |
| POST | `/operations/payments/{id}/refund` | `amount_kes`, `reason` | Partial or full refund of a hand-recorded payment. A PesaCore row returns `409 gateway_refund_required`. |
| GET | `/operations/payments/transactions` | `status`, `search`, `page`, `page_size` | Paginated M-Pesa transactions with attempt state, receipt and refunds. |
| POST | `/operations/payments/transactions/{id}/reconcile` | – | Re-reads one transaction from PesaCore and stores the verified state. |
| POST | `/operations/payments/transactions/reconcile` | – | Re-checks up to 25 unfinished transactions from the last 7 days. Returns `checked`, `changed` and `errors`. |
| POST | `/operations/payments/transactions/{id}/refund` | `amount_kes`, `reason` | Records a refund that staff send back from the till or bank account. PesaCore has no refund API, so the provider is not called. Updates the ledger and writes `payment.refunded_manually`. |

#### Reports

| Method | Path | Result |
| --- | --- | --- |
| GET | `/operations/reports/summary` | Visit counts by status, unassigned and upcoming visits, nurse verification and credential queue, open complaints, net money, coverage by area and nurse workload for 30 days. |

### Privacy and data-subject requests

Policy: [CONSENT-AND-DSAR.md](CONSENT-AND-DSAR.md). Any signed-in account acts on its own data.

| Method | Path | Body/query | Result |
| --- | --- | --- | --- |
| GET | `/privacy/requests` | – | Up to 50 of the caller's requests, newest first, with status, due date and answer note. |
| POST | `/privacy/requests` | `request_type` (`export`, `correction`, `erasure`), `details` | `201`. A reference and a 30-day due date. `409 request_already_open` while one is open. |
| GET | `/privacy/export` | – | JSON attachment with the account, care circle, appointments, visits, payments, consents and counts. Audit event `privacy.data_exported`. |
| GET | `/privacy/operations/requests` | `status` (optional) | Administrator list of up to 200 requests, with account name and email. |
| POST | `/privacy/operations/requests/{id}/answer` | `status` (`received`, `in_progress`, `completed`, `refused`), `note` | Administrator answer. A note is required to complete or refuse. Audit event `privacy.request_answered`. |

An erasure request removes only what the law allows. Clinical, payment and audit records stay, and
the written answer says so.

### Messages (email and SMS)

Every attempt is stored, whether it succeeds, is skipped or fails. SMS needs `SMS_GATEWAY_URL` and
`SMS_API_KEY`; without them SMS rows are `skipped` with the reason. Email uses the configured mail
backend.

| Method | Path | Body/query | Result |
| --- | --- | --- | --- |
| GET | `/notifications/preferences` | – | The caller's email, SMS, reminder and booking-update choices, plus `sms_available` (true only when a gateway is configured) and `support_phone` for a call fallback. |
| PUT | `/notifications/preferences` | `email_enabled`, `sms_enabled`, `visit_reminders`, `appointment_updates` | Saves all four choices. |
| GET | `/operations/messages/deliveries` | `channel`, `status`, `kind`, `search`, `page`, `page_size` | Paginated delivery log with recipient, body, attempts and the last error. |
| POST | `/operations/messages/deliveries/{id}/retry` | – | Queues a failed, skipped or suppressed message again. A sent message returns `409 message_already_sent`. |
| POST | `/operations/messages/reminders/run` | – | Runs the reminder sweep now. Returns `{queued, skipped}`; a visit is reminded once. |
| GET | `/operations/messages/templates` | `channel` (optional) | Every editable template. |
| PATCH | `/operations/messages/templates/{id}` | `subject`, `body`, `is_active` | Updates one template. Unknown `{{ placeholders }}`, an SMS longer than 320 characters, or an email without a subject returns `400`. |

### Notifications (in-app)

Every signed-in account has its own feed. Messages are short and never include clinical detail.

| Method | Path | Body/query | Result |
| --- | --- | --- | --- |
| GET | `/notifications/` | `unread=true` (optional) | Newest 50 notifications plus the `unread` total. |
| GET | `/notifications/unread-count` | – | `{"unread": n}` for the badge. |
| POST | `/notifications/{id}/read` | – | Marks one of the caller's notifications read. Another account returns `404`. |
| POST | `/notifications/read-all` | – | Marks every unread notification read. |
| GET | `/notifications/preferences` | – | Email, SMS, reminder and booking-update choices, `sms_available` and `support_phone`. |
| PUT | `/notifications/preferences` | `email_enabled`, `sms_enabled`, `visit_reminders`, `appointment_updates` | Saves the choices. In-app notifications are always on. |

Visits requested, confirmed, moved or cancelled, payments and refunds, credential reviews and
complaint decisions create a notification on the server.

### Audit

| Method | Path | Role | Result |
| --- | --- | --- | --- |
| GET | `/audit/events` | admin | Paginated audit trail. Filters: `action`, `actor_email`, `page`, `page_size`. |

## Status codes and error codes

| Status | Meaning | Common codes |
| --- | --- | --- |
| 400 | Validation or domain rule | `validation_error`, `invalid_code`, `mfa_setup_missing`, `invalid_reset_token`, `csrf_header_required`, `recipient_has_appointments`, `invalid_booking_date`, `booking_too_soon`, `missed_reason_required`, `summary_required`, `cannot_change_self`, `licence_required`, `invalid_decision`, `invalid_refund_amount`, `appointment_not_payable`, `reference_mismatch`, `invalid_verification_token`, `invalid_password`, `mfa_not_enabled`, `document_type_not_allowed`, `document_too_large` |
| 401 | No session or invalid token | `not_authenticated`, `session_expired`, `token_not_valid`, `account_unavailable` |
| 403 | Role or permission denied | `permission_denied`, `mfa_required_for_role` |
| 404 | Object not found | `not_found`, `session_not_found`, `appointment_not_found`, `recipient_not_found`, `visit_not_found`, `credential_not_found`, `document_not_found`, `customer_not_found`, `account_not_found`, `service_not_found`, `complaint_not_found`, `payment_not_found` |
| 409 | Business conflict | `slot_full`, `appointment_not_cancellable`, `reference_error`, `nurse_not_assignable`, `nurse_not_available`, `nurse_double_booked`, `visit_already_started`, `visit_closed`, `invalid_visit_transition`, `treatment_consent_required`, `consent_already_recorded`, `credential_locked`, `appointment_not_reschedulable`, `appointment_cancelled`, `credential_reviewed`, `message_suppressed`, `document_locked`, `already_refunded`, `cannot_suspend_admin`, `already_paid`, `gateway_refund_required`, `transaction_not_paid` |
| 503 | Gateway not configured or unavailable | `gateway_unconfigured` |
| 429 | Rate limited or locked out | `rate_limited`, `account_locked` |

## Rate limits (default)

| Scope | Limit |
| --- | --- |
| Anonymous | 60/min |
| Authenticated | 240/min |
| Login | 10/min plus 5 failures per email + IP / 15 min |
| Registration | 5/hour |
| MFA actions | 10/min plus 5 code failures / 15 min |
| Password reset | 5/hour |
| Email verification and resend | 5/hour per account and address |

Limits are environment-configurable and use Redis outside local development.

## Versioning

The URL prefix is `/api/v1`. Breaking changes require a new prefix. New optional fields may be
added within v1.
