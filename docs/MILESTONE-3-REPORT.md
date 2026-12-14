# Milestone 3 report — Nurse workspace

Date: 12 December 2026. Environment: development workspace and PostgreSQL 16. Synthetic data only.

## Implemented functionality

- **Nurse professional profile**: registration number, licence expiry, qualifications, specialities,
  years of experience, biography and an accepting-visits switch.
- **Credentials**: nurses submit licence, identity, police clearance, indemnity or other records.
  Administrators verify or reject them in Django admin. Verified records are locked. Assignment
  requires a verified profile and a current verified nursing licence, with at least one more check:
  active account, enrolled second factor and accepting visits.
- **Availability**: weekly Monday–Saturday windows with server-side overlap and ordering validation.
  Time off blocks future assignment. Both are managed by the nurse in the workspace.
- **Assignment**: administrators see requested and confirmed appointments and choose a verified
  nurse. The server checks readiness, weekly availability, time off and double booking under a
  PostgreSQL advisory lock. Reassignment is allowed before the visit starts.
- **Authorised patient summary**: a nurse sees only visits assigned to them. The summary contains
  recipient name, age, relationship, phone, address, access instructions, request notes and booking
  consent metadata. It excludes account email, security settings and unrelated records.
- **Visit workflow**: Scheduled → On the way → In progress → Completed, with a separate Missed path
  that requires a reason. Completion requires patient presence, a summary of at least 20 characters
  and a granted consent to care. Completion updates the appointment and closes the clinical record.
- **Clinical observations**: temperature, blood pressure, pulse, respiratory rate, oxygen saturation,
  blood glucose, weight and clinical notes. Units are set by the server. Values outside plausible
  ranges are rejected. Records are append-only through the API and rejected after the visit closes.
- **Consent capture**: one treatment and one data-sharing record per visit, with granted/refused
  state, verbal/written method, name, relationship, note, nurse and timestamp.
- **Patient visibility**: patients see the assigned nurse and visit status on appointments. Clinical
  records are not exposed in this milestone.
- **Nurse and administrator screens**: Today, visits, visit detail, availability, professional
  profile, and the assignment queue. Loading, empty and error states are included.
- Audit events for assignment, profile, credentials, availability, time off, status, observations
  and consent.

## Files created and modified

Backend created:
- `apps/nurses/{models,serializers,views,urls,services,admin,signals,apps}.py`, migrations and tests
- `apps/visits/{models,serializers,views,urls,services,admin,apps}.py`, migrations and tests
- `apps/operations/{serializers,views,urls,apps}.py`
- `apps/nurses/migrations/0001_initial.py`, `apps/visits/migrations/0001_initial.py`,
  `apps/bookings/migrations/0002_alter_appointment_status_and_more.py`

Backend modified:
- `config/settings/base.py` (applications), `config/urls.py` (nurse, visits and operations routes)
- `apps/bookings/models.py` (`missed` status, assignment index)
- `apps/bookings/serializers.py` and `views.py` (nurse name, visit status, query optimisation)
- `apps/audit/models.py` (new action labels), `backend/docs/openapi.yaml`

Frontend created:
- `pages/nurse/{Today,Visits,VisitDetail,Availability,ProfessionalProfile}.tsx`
- `pages/admin/Assignments.tsx`

Frontend modified:
- `lib/api.ts` (nurse, visit and operations types and methods)
- `App.tsx` (role-aware home, new routes), `components/AppShell.tsx` (nurse and admin navigation)
- `components/icons.tsx` (phone icon)
- `pages/app/Appointments.tsx` (nurse and visit status), `pages/app/Overview.tsx` (admin copy)

## Database changes

- `nurses_nurseprofile`, `nurses_nursecredential`, `nurses_nurseavailability`, `nurses_nursetimeoff`.
- `visits_visit`, `visits_observation`, `visits_visitconsent`.
- `bookings_appointment`: status now includes `missed`; new nurse/date index. Clinical data stays in
  the visit, not the booking.

No existing patient, booking or payment data was rewritten. Migrations applied cleanly.

## API endpoints

Nurse: `/nurses/profile`, `/nurses/credentials` (+ `/{id}`), `/nurses/availability`,
`/nurses/time-off` (+ `/{id}`), `/nurses/schedule`, `/nurse/visits`,
`/nurse/visits/{reference}`, `/nurse/visits/{reference}/notes`,
`/nurse/visits/{reference}/status`, `/nurse/visits/{reference}/observations`,
`/nurse/visits/{reference}/consent`.

Administrator: `/operations/appointments`, `/operations/nurses`,
`/operations/appointments/{reference}/assign`.

Full request and response detail: [API.md](API.md) and the generated
[OpenAPI schema](../backend/docs/openapi.yaml). Schema errors: 0; 8 non-blocking warnings remain for
enum naming and operation-id suffixes.

## Test results

- Backend: **88 passed** on PostgreSQL 16. Milestone 3 adds **35 tests**.
- New coverage: profile creation and role access, verification and licence expiry, MFA effect on
  assignability, credential validation and locking, availability overlap/Sunday/reversed windows,
  time off rules, administrator-only assignment, unverified/unavailable/on-leave nurses, double
  booking under a single nurse, reassignment before start, blocked reassignment after start, nurse
  visit isolation, patient-summary minimisation, full status flow, summary and presence rules,
  consent requirement and duplication, missed visits, observation units and ranges, closed-record
  rejection, patient nurse visibility without clinical data, and operations access control.
- Django checks clean. Migration drift: none. OpenAPI: 0 errors.
- Frontend: TypeScript and production PWA build pass.
- Browser-tested with synthetic accounts:
  - Administrator saw two requested visits, selected a verified nurse and assigned one. The UI
    showed the nurse on the card with no error.
  - Nurse logged in with MFA, saw the assignment on Today and Visits, opened the authorised summary,
    recorded verbal consent, recorded temperature/BP/pulse and a clinical note, started the visit,
    and completed it with a summary.
  - Patient appointment history showed the visit as Completed and the assigned nurse.
  - New nurse screens were checked at 390 px with no horizontal page overflow.
- Not browser-tested: the time-off form, credential submission form, reassignment through the UI,
  and administrator credential-review screens in Django admin. Their server paths are covered by
  API tests.

## Outstanding issues

- Credential documents are stored as references, not uploaded files. Encrypted document storage and
  an in-product verification queue are not built; verification is done in Django admin.
- Clinical procedures, formal amendment versions and a patient-facing clinical record are not built.
  Closed visits are immutable, which is safe but does not support corrections yet.
- The patient cannot yet download or view the clinical summary. This needs a consent and access
  design in a later milestone.
- No independent second-person review of completed records. Add this to clinical governance.
- Assignment is manual. Capacity is still based on the business window limit, not summed nurse
  availability, so booking availability and nurse capacity can diverge.
- No notifications on assignment or completion (Milestone 6). Operations must monitor the queue.
- Payments remain Milestone 5. No nurse payouts or visit invoices exist.
- Production hosting, private repository, TLS, SMTP, Redis and backups remain outstanding.

## Deployment instructions

1. Deploy the new backend and frontend. Run migrations; this adds seven tables and one appointment
   index.
2. Create nurse accounts with `create_staff`. Each nurse enrols a second factor at first sign-in.
3. The nurse completes the professional profile, submits the nursing licence and sets availability
   and time off.
4. Check the licence against the Nursing Council record. Verify the profile and credential in Django
   admin, then confirm `is_assignable: true` in `/operations/nurses`.
5. Run a synthetic requested visit through assignment, consent, observation and completion in
   staging. Verify the audit events and that the patient sees only the nurse and status.
6. Keep live clinical use disabled until the Milestone 7 governance and security gates pass.

## Next milestone

**Milestone 4 — Administration dashboard.** Customer and nurse management through the product,
credential verification queue, booking oversight, service and price management, coverage, payment
and complaint queues, and operational reporting. Replace the current Django-admin verification step
and manual assignment queue with the full dashboard.
