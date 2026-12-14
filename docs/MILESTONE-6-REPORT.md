# Milestone 6 report — email, SMS and location services

**Status: complete.** Date: 13 December 2026. Synthetic data only.

Milestone 6 adds the email and SMS channels, the delivery queue and its audit log, visit
reminders, per-account message preferences, booking location pins, coverage-zone checks and a
directions link for the assigned nurse. In-app notifications from Milestone 5 remain the always-on
channel.

## What the milestone adds

### Email and SMS

- **Approved templates.** Twelve templates (email and SMS for six message kinds) are copied into
  the database by a data migration. Administrators can edit the text through the API. A template
  may use only the allowlisted placeholders: first name, reference, service, date, window, area,
  address, nurse name, reason and the office phone. Unknown placeholders are rejected.
- **Queue and outbox.** Sending never blocks or rolls back a booking. A message is rendered and
  stored first, then handed to Celery after the transaction commits. Each row records the channel,
  recipient, rendered subject and body, state, attempt count, provider reference and last error.
- **Messages on real events.** A visit request, confirmation with a nurse, move, cancellation and
  nurse assignment each queue an email and an SMS to the family, plus an assignment email and SMS to
  the nurse. A cancelled visit also notifies the nurse in-app.
- **No clinical detail.** Only booking facts are passed in. SMS text is capped at 320 characters,
  and longer text is skipped rather than truncated silently. A test books with a sensitive note and
  asserts that neither the note nor its subject appears in any message.
- **Honest failure.** Email uses the configured Django mail backend (console locally, SMTP in a
  hosted deployment). SMS calls a configured HTTPS gateway with a bearer key. Without
  `SMS_GATEWAY_URL` and `SMS_API_KEY`, the row is `skipped` with "SMS gateway is not configured."
  and nothing is sent. The system never fakes a delivery.
- **Retry with backoff.** Temporary SMS failures and mail errors keep the row `queued` with a later
  attempt time, doubling the wait each time. After `MESSAGING_MAX_ATTEMPTS` (default 4) the row is
  `failed`. A permanent provider refusal stops at once.
- **Reminders.** A task finds active visits whose window starts within `REMINDER_LEAD_HOURS`
  (default 24) and queues one email and one SMS per visit. A unique dedupe key per visit and
  channel makes the sweep idempotent.
- **Preferences.** Each account chooses email, SMS, visit reminders and booking updates. In-app
  notifications always stay on. A suppressed channel writes a `suppressed` row with the reason.
- **Administrator log.** The Messages page lists every attempt with filters, the last error, the
  full body, a retry action and a "Send reminders now" button.

### Location and service areas

- **Optional pin at booking.** The booking form offers "Use my location", which reads the browser
  geolocation and sends `latitude` and `longitude`. The address remains required.
- **Coverage rule.** Each service area can hold a centre and a radius. A pin outside the radius is
  refused with a field error naming the area. An area without a centre accepts a pin without a
  distance check. A radius without a centre is rejected for administrators.
- **Seeded centres.** `seed_catalogue` sets approximate centres and a 4 km radius for the ten
  seeded Nairobi areas, and never overwrites an existing centre.
- **Navigation.** The appointment, operations list and nurse visit detail carry a Google Maps
  directions link built from the pin, or from the address when no pin exists. The nurse visit page
  shows "Open directions in Maps".

## Files

Backend:

- `apps/messaging/`: `models.py`, `templates.py`, `services.py`, `events.py`, `sms.py`, `tasks.py`,
  `serializers.py`, `views.py`, `urls.py`, `admin.py`,
  `migrations/0001_initial.py`, `migrations/0002_seed_templates.py`,
  `management/commands/send_queued_messages.py`, `management/commands/send_visit_reminders.py`,
  `tests/test_messaging.py`.
- `apps/notifications/`: `models.py` (preferences), `serializers.py`, `views.py`, `urls.py`,
  `admin.py`, `migrations/0002_notificationpreference.py`.
- `apps/catalogue/`: area centre, radius and `covers()`; `migrations/0002_...`;
  `management/commands/seed_catalogue.py`.
- `apps/bookings/`: appointment pin fields and `migrations/0003_...`; booking validation, message
  hooks, navigation URL.
- `apps/core/geo.py`: haversine distance and Maps link.
- `apps/nurses/services.py`, `apps/operations/services.py`, `apps/bookings/views.py`: message
  hooks.
- `apps/operations/serializers.py`: area coverage fields and navigation URL.
- `config/settings/base.py`, `config/urls.py`, `.env.example`: SMS settings, retry and reminder
  settings, Celery beat schedule, messaging routes.

Frontend:

- `src/lib/api.ts`: preferences, delivery log, templates, appointment pin and navigation types.
- `src/pages/app/Book.tsx`: "Use my location", captured-pin display, pin sent with the booking.
- `src/pages/app/Profile.tsx`: message preference toggles and save.
- `src/pages/admin/Messages.tsx`: delivery log, filters, retry, reminder sweep.
- `src/pages/nurse/VisitDetail.tsx`: directions link.
- `src/components/AppShell.tsx`, `src/App.tsx`, `src/components/icons.tsx`: Messages route, nav and
  icon.

## Database changes

| Migration | Change |
| --- | --- |
| `messaging.0001_initial` | `messagetemplate`, `outboundmessage` |
| `messaging.0002_seed_templates` | twelve approved templates |
| `notifications.0002_notificationpreference` | `notificationpreference` |
| `bookings.0003_appointment_latitude_appointment_longitude` | optional pin on an appointment |
| `catalogue.0002_servicearea_latitude_servicearea_longitude_and_more` | area centre and radius |

No existing row was rewritten. All new columns are nullable or defaulted, and preferences are
created on first use with every channel on.

## Endpoints

- `GET /notifications/preferences`, `PUT /notifications/preferences`.
- `GET /operations/messages/deliveries`, `POST /operations/messages/deliveries/{id}/retry`,
  `POST /operations/messages/reminders/run`, `GET /operations/messages/templates`,
  `PATCH /operations/messages/templates/{id}`.
- `POST /bookings/` now accepts optional `latitude` and `longitude` and returns `navigation_url`.
- All `/operations/*` routes, including messages, require the administrator role.

See [API](API.md) for bodies, filters and errors.

## Checks run

- Backend suite: **187 tests pass**, including 21 new messaging, preference and location tests.
- `manage.py check`: clean. No migration drift (`makemigrations --check`).
- OpenAPI generation: **0 errors, 20 warnings** (operation ID naming only).
- Frontend: `npm run build` passes.
- Dev database migrated, area centres seeded, and the reminder and delivery commands run by hand.
- Browser, administrator: the Messages page showed four rows for one visit — two sent emails and
  two skipped SMS with "SMS gateway is not configured." The reminder sweep reported
  "0 visits queued, 1 skipped" on the second run, proving the dedupe key.
- Browser, patient: the profile showed the four preference toggles; turning SMS off and saving
  showed the success message, and the stored row changed to `sms_enabled = False`.
- Browser, patient: "Use my location" captured a pin at `-1.292000, 36.783000` after the browser
  permission was granted.
- No horizontal overflow on the patient profile at 345 px in a 360 px viewport.

## Not verified by hand

- A real SMS. No gateway key exists in this workspace, so every SMS row is skipped; the send path
  is covered by tests with a stubbed gateway, including retry and permanent failure.
- A real SMTP delivery. Local email uses the console backend and tests use the locmem backend.
  The browser shows rows marked sent, but no external mail server accepted them.
- Celery worker and beat in a running stack. Tasks ran eagerly or by management command here.
- A live reminder arriving a day before a visit. The sweep was run by hand and is covered by tests.
- A pin inside a configured area end to end through the form. The capture works and the API
  accepts or refuses the pin in tests; the form was not submitted with a pin.

## Outstanding issues and limits

- SMS receipts are not ingested. The log records that a provider accepted a message, not that a
  handset received it.
- Email bounce and complaint handling, unsubscribe lists and a verified sending domain are
  deployment work.
- Templates are edited through the API or Django admin, not in the Messages page.
- Reminder timing is a single lead window. There is no second reminder, no quiet-hours rule and no
  per-visit reminder override.
- A pin is optional and coverage is enforced only when a pin is sent. Address text is not geocoded.
- Coverage is a circle per area. Overlapping areas and boundary streets need manual review.
- The delivery log keeps every row. The Milestone 7 retention command now deletes finished
  messages older than `RETENTION_MESSAGE_DAYS`.
- There is no SMS fallback when an email fails, and no delivery preference per message kind beyond
  the four account choices.

## Deployment steps

1. Set the mail backend and SMTP values: `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_HOST_USER`,
   `EMAIL_HOST_PASSWORD`, `DEFAULT_FROM_EMAIL`.
2. Set `SMS_GATEWAY_URL`, `SMS_API_KEY` and `SMS_SENDER_ID` from the approved provider. Leave them
   empty to keep SMS off.
3. Set `REMINDER_LEAD_HOURS`, `MESSAGING_MAX_ATTEMPTS` and `MESSAGING_RETRY_BASE_SECONDS` if the
   defaults do not fit operations.
4. Run `python manage.py migrate` for the five migrations, then
   `python manage.py seed_catalogue` once to set the seeded area centres.
5. Run a Celery worker and Celery beat. The beat schedule delivers due messages every five minutes
   and queues reminders every fifteen minutes.
6. Review the twelve templates in the dashboard, confirm the office phone number, then send one
   test email and one test SMS before the pilot.
7. Ask the SMS provider to register the sender ID and approve the transactional template wording.

## Next milestone

Milestone 7: security and regulatory readiness — email verification, recovery-code rotation,
encrypted document storage, backup and restore, log shipping, penetration-test remediation,
consent and retention policies, ODPC and Digital Health Agency evidence, and an incident response
rehearsal. Do not start it without instruction.
