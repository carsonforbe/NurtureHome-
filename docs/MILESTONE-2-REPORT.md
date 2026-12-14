# Milestone 2 report — Public website and patient application

Date: 12 December 2026. Environment: development workspace, synthetic data only. Brand updated to
**Nurture Homecare Services** with the supplied teal emblem direction and the tagline
*Reliable · Caring · Professional*.

## Implemented functionality

- Rebranded the entire client: teal palette, circular emblem mark, wordmark, PWA name and icons,
  new hero photography, sign-in copy, recovery-code documents and email copy.
- Real service catalogue with categories, summaries, durations, preparation notes and prices.
  Public catalogue and coverage API. Administrators manage services and areas in Django admin.
- Initial Nairobi service areas and seven nursing services, seeded as editable operational data
  (not mock data).
- Patient profile: date of birth, preferred language, emergency contact.
- Care circle: an automatic self recipient plus family recipients. A family recipient needs a
  relationship, a written authorisation note, explicit permission and a recorded confirmation time.
- Booking engine:
  - Monday–Saturday visits, 14-day horizon, 4-hour minimum notice.
  - Morning, afternoon and evening windows with configurable capacity.
  - PostgreSQL advisory locks around capacity checks.
  - Active service and covered-area validation.
  - Server-derived visit fee and travel fee; client-supplied prices are ignored.
  - Consent to care and consent to share details with the assigned nurse are mandatory.
  - Unique reference (`NHC-YYMMDD-XXXXXX`).
  - Duplicate active booking prevention and conflict errors for full slots.
- Appointment list and detail for the account owner only, with cancellation and reason. Cancelled
  slots return to availability.
- Patient application screens: live service catalogue, booking form with price summary,
  confirmation, appointment history, care circle and care details.
- Portal overview shows the next active visit with status, reference and address.
- Loading, empty, error and permission states throughout. Patient-only navigation for staff.
- Mobile layout checked at 390 px; booking screen overflow defect fixed.

## Files created and modified

Backend created:
- `apps/catalogue/{models,serializers,views,urls,admin}.py`, migrations, catalogue tests,
  `management/commands/seed_catalogue.py`
- `apps/patients/{models,signals,serializers,views,urls,admin}.py`, migrations, tests
- `apps/bookings/{models,services,serializers,views,urls,admin,constants}.py`, migrations, tests
- `apps/core/api_errors.py`, `apps/core/serializers.py`
- Migration files `catalogue/0001`, `patients/0001`, `bookings/0001`

Backend modified:
- `config/settings/base.py` (new apps, booking rules, brand defaults)
- `config/urls.py` (catalogue, patients, bookings)
- `apps/accounts/emails.py` (brand), OpenAPI schema regenerated

Frontend created:
- `src/pages/Services.tsx`
- `src/pages/app/{Book,Appointments,CareCircle}.tsx`
- `src/lib/format.ts`

Frontend modified:
- Brand tokens (`tailwind.config.js`), `ui.tsx` logo, `index.html`, PWA manifest
- `App.tsx` routes and login return path with query string
- `AppShell.tsx` patient/staff navigation
- `Landing.tsx`, `Login.tsx`, `Register.tsx`, `Mfa.tsx`, `AuthLayout.tsx`, `SiteHeader.tsx`,
  `SiteFooter.tsx`
- `Overview.tsx` next visit, `Profile.tsx` care details, `Security.tsx` document name
- `lib/api.ts` catalogue, patient and booking methods

Documentation: README, API, architecture, security, deployment, milestones and this report.

## Database changes

- `catalogue_servicearea`, `catalogue_service`
- `patients_patientprofile`, `patients_carerecipient` (one self recipient per owner)
- `bookings_appointment` with owner, recipient, service and area protection, price snapshots,
  consent records, cancellation fields and nurse assignment placeholder
- Seed data: 10 Nairobi service areas, 7 nursing services

## API endpoints

Public: `GET /api/v1/catalogue/services`, `GET /api/v1/catalogue/services/{slug}`,
`GET /api/v1/catalogue/service-areas`.

Patient: `GET|PATCH /api/v1/patients/profile`, `GET|POST /api/v1/patients/recipients`,
`GET|PATCH|DELETE /api/v1/patients/recipients/{id}`,
`GET /api/v1/bookings/availability`, `GET|POST /api/v1/bookings/`,
`GET /api/v1/bookings/{reference}`, `POST /api/v1/bookings/{reference}/cancel`.

Full request and response detail: [API.md](API.md), [OpenAPI schema](../backend/docs/openapi.yaml).

## Test results

- Backend: **53 passed** on PostgreSQL 16 (28 from Milestone 1, 25 new).
  New coverage: active-only catalogue, area coverage, self-recipient creation, family
  authorisation requirements, recipient privacy and deletion protection, server-side price
  snapshots, consent, inactive service/area, dates and Sundays, duplicates, capacity conflicts,
  availability counts, appointment ownership, cancellation and slot release, staff access denial.
- Django checks: clean. Migration drift: none. OpenAPI validation: clean, two non-blocking
  operation-id warnings resolved by suffixes.
- Frontend: TypeScript and production PWA build pass.
- Browser-verified with a synthetic patient: new brand landing, live catalogue (7 services),
  booking request with reference and price, appointment history, care-circle authorisation, mobile
  booking layout without horizontal overflow.
- Not browser-tested: cancel confirmation dialog, family-member booking screen after adding a
  relative, password reset screens, nurse/admin workspaces.

## Outstanding issues

- Payments are not implemented (Milestone 5). Visits are recorded as **requested**, not paid or
  confirmed. The UI states this clearly.
- Nurse assignment and nurse-level availability are Milestones 3–4. Slot capacity is a business
  limit, not individual nurse scheduling.
- No booking confirmation email or SMS yet (Milestone 6). Operations must review requests manually.
- Rescheduling, saved addresses, recurring visits and dependant document uploads are not built.
- Email ownership verification, recovery-code regeneration and production hosting remain open.
- Price and area seed data need founder approval before launch.
- Clinical records, consent for treatment and visit documentation are not part of this milestone.
  Booking consent covers data sharing, not clinical consent.

## Deployment instructions

1. Apply migrations and run `seed_catalogue`. Review prices and areas in Django admin.
2. Configure the new optional booking variables: `BOOKING_WINDOW_CAPACITY` (default 2),
   `BOOKING_HORIZON_DAYS` (14), `BOOKING_LEAD_HOURS` (4), `BOOKING_CONSENT_VERSION`.
3. Deploy backend and frontend using [DEPLOYMENT.md](DEPLOYMENT.md). Production requires
   PostgreSQL, Redis, HTTPS and secure cookies as before.
4. Run a synthetic booking through staging and verify price, reference and capacity.
5. Keep live patient care disabled until Milestone 7 governance work is complete.

## Next milestone

**Milestone 3 — Nurse workspace.** Nurse profiles and credential verification, availability and
schedule management, assignment review, authorised patient summaries, visit status updates,
clinical observations, procedures, consent capture, completion and traceable amendments.
