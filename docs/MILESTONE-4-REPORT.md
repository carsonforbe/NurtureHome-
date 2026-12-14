# Milestone 4 report — Administration dashboard

Date: 13 December 2026. Environment: development workspace, PostgreSQL 16. Synthetic data only.

## Implemented functionality

- **Booking oversight**: every appointment with status, date-range, nurse and free-text search.
  Administrators cancel on behalf of the business with a recorded reason, and move an active visit
  to another date and window. Cancellation is refused once a visit has started; a scheduled visit
  becomes `missed` when the booking is cancelled. Rescheduling checks the booking window, Monday to
  Saturday, and the assigned nurse's availability.
- **Nurse and credential management**: credential review queue with nurse name, kind, reference,
  issuer and expiry. A decision is recorded once with an optional note. Profile approval requires a
  current verified nursing licence; withdrawal removes assignability immediately. Nurse records show
  qualifications, specialities, second-factor state, weekly availability, time off and every
  credential. Administrators can suspend or restore a nurse account.
- **Customer management**: patient accounts with visit counts, completed visits, net amount paid,
  last visit date and account state. Search by name, email or phone. A record shows the last 20
  visits and payments. Suspension sets the account inactive, invalidates live access tokens and
  revokes every registered session; a reason is recorded in the audit trail.
- **Service and price management**: add services and areas; edit price, duration, summary,
  description and preparation; pause or publish either. Slugs are generated once and kept stable.
  Existing bookings keep the price agreed at request time.
- **Payment and refund ledger**: staff record money already received against an appointment, with
  method, receipt number and date. Partial and full refunds need a reason and cannot exceed the
  amount received. Cancelled appointments cannot take a payment. This is explicitly a manual ledger;
  gateway settlement belongs to Milestone 5.
- **Complaints**: log a concern raised by phone or email, linking the account by email and the visit
  by reference. Status flow `new` → `in_review` → `resolved` or `dismissed`, with a required closing
  note. Dismissed complaints can be reopened.
- **Operational report**: visit counts by status, unassigned and upcoming visits, nurse verification
  and credential queue, open and resolved complaints, net money, coverage by area and 30-day nurse
  workload. Figures are computed from the live database.
- **Authorisation**: every `/operations/*` route requires the `admin` role. Patients and nurses
  receive `403`. An administrator cannot suspend their own account, and administrator accounts
  cannot be suspended from the dashboard.
- **Audit**: account suspension and restoration, credential review, nurse verification and
  withdrawal, business cancellation, rescheduling, service and area changes, complaint logging and
  status changes, payment recording and refunds all write audit events with actor and reason.
- **Screens**: Reports, All bookings, Nurses, Customers, Payments, Complaints and Services and prices,
  with loading, empty and error states. Administrators reach them from the portal sidebar.

## Files created and modified

Backend created:
- `apps/operations/models.py` — `Complaint`, `ComplaintCategory`, `ComplaintStatus`, `Payment`,
  `PaymentMethod`, `PaymentStatus`.
- `apps/operations/services.py` — account status, credential review, nurse verification, business
  cancellation, rescheduling, service and area updates, complaints, payments and refunds.
- `apps/operations/admin.py` — Django admin registration for complaints and payments.
- `apps/operations/migrations/0001_initial.py`.
- `apps/operations/tests/{__init__.py,test_operations.py}` — 49 tests.

Backend modified:
- `apps/operations/serializers.py` — administration serializers and validation; appointment and
  nurse serializers extended.
- `apps/operations/views.py`, `apps/operations/urls.py` — new routes and filters.
- `backend/docs/openapi.yaml` — regenerated.

Frontend created:
- `pages/admin/{Reports,Bookings,Nurses,Customers,Payments,Complaints,Services}.tsx`.

Frontend modified:
- `lib/api.ts` — administration types and methods; expanded nurse and appointment types.
- `App.tsx` — seven new administrator routes.
- `components/AppShell.tsx` — administrator navigation with scrollable sidebar.
- `pages/app/Overview.tsx` — administrator copy and report link.

Documentation: `README.md`, `docs/ARCHITECTURE.md`, `docs/API.md`, `docs/SECURITY.md`,
`docs/MILESTONES.md`, this report.

## Database changes

- `operations_complaint`: reference, raising person snapshot, optional account and appointment,
  category, subject, details, status, assignee, resolution note, resolution time.
- `operations_payment`: reference, appointment, amount, method, receipt, received date, status,
  refunded amount and reason, recording administrator.
- Two indexes per model for status/date filtering.

No existing table was altered and no historical booking, visit or payment value was rewritten.
Migration `operations.0001_initial` applied cleanly on the development database.

## API endpoints

All under `/api/v1/operations`, administrators only.

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/appointments` | Oversight list with `status`, `date`, `date_from`, `date_to`, `nurse`, `search`, `unassigned` |
| POST | `/appointments/{reference}/assign` | Assign or reassign a visit |
| POST | `/appointments/{reference}/cancel` | Business cancellation with a reason |
| POST | `/appointments/{reference}/reschedule` | Move an active appointment |
| GET | `/nurses` | Nurse roster with `search`, `assignable`, `pending_verification` |
| GET | `/nurses/{profile_id}` | Profile, credentials, availability and time off |
| POST, DELETE | `/nurses/{profile_id}/verification` | Approve or withdraw profile verification |
| GET | `/credentials` | Review queue by status |
| POST | `/credentials/{id}/review?decision=verify\|reject` | Record one review decision |
| GET | `/customers` | Customer list with `search` and `state` |
| GET | `/customers/{user_id}` | Customer summary with recent visits and payments |
| POST, DELETE | `/customers/{user_id}/suspend`, `/restore` | Suspend or restore access |
| POST, DELETE | `/nurses/{user_id}/suspend`, `/restore` | Suspend or restore a nurse account |
| GET, POST | `/services` | List every service or add one |
| PATCH | `/services/{id}` | Update price, duration, copy or publication |
| GET, POST | `/areas` | List every area or add one |
| PATCH | `/areas/{id}` | Update fee, sub-county, notes or publication |
| GET, POST | `/complaints` | List complaints or log one |
| POST | `/complaints/{id}/status` | Move a complaint through its status flow |
| GET, POST | `/payments` | List payments or record one |
| POST | `/payments/{id}/refund` | Partial or full refund |
| GET | `/reports/summary` | Operational report |

Full request bodies and error codes are in [API](API.md). The generated schema is
[`backend/docs/openapi.yaml`](../backend/docs/openapi.yaml).

## Test results

- Backend suite: **137 tests passed** (49 new). Command:
  `cd backend && ./.venv/bin/python -m pytest`.
- New tests cover role denial for every administration area, customer counts and search, suspension
  with session revocation and audit, self-suspension refusal, restore, cancellation with the linked
  visit closed, refusal after a visit starts, reason validation, rescheduling success, Sunday
  rejection and nurse-availability conflict, oversight filters, credential queue and single review,
  licence-required verification, verification withdrawal, nurse detail, nurse suspension and its
  effect on assignability, service creation with a generated slug, price and duration validation,
  audit of a price change, catalogue hiding for a paused service, area creation and negative fee
  rejection, complaint logging with account linking, unknown appointment reference, closing-note
  requirement, resolution, payment recording, refusal for a cancelled appointment, future-date
  rejection, partial then full refund, over-refund rejection, and report totals.
- Django check: no issues. No migration drift (`makemigrations --check`).
- OpenAPI: **0 errors, 15 warnings** (enum name collisions and operation-id suffixes; schema builds).
- Frontend: TypeScript and production PWA build pass.
- Browser, signed in as the synthetic administrator with a second factor:
  - signed in and reached the new navigation;
  - moved requested visit `NHC-261212-SFEBE4` from Monday 14 to Wednesday 16 December and saw the
    confirmation and updated card;
  - recorded a KES 5,700 payment against `NHC-261212-CBPNHV`, then refunded KES 700 with a reason;
    totals changed to KES 5,700 recorded, KES 700 refunded and KES 5,000 net, and the payment showed
    "Partially refunded";
  - logged complaint `CMP-261213-91E958`; dismissing it without a note was refused with the server
    message, and "Start review" with a note moved it to "In review";
  - opened the nurse record and saw the verified licence, registration number and weekly
    availability;
  - customer list showed net paid amount and suspension control;
  - service page showed live prices and save controls;
  - report page showed live counts, coverage by area and nurse workload.
- Not verified in the browser: suspend and restore of a customer or nurse account, credential
  review, service and area creation, and the full refund path. These have automated test coverage
  only.

## Outstanding issues and limits

- Payments are a manual ledger. No gateway, no receipt document, no automatic refund transfer until
  Milestone 5. Amounts are recorded, never charged.
- There is no notification queue. Booking, complaint and refund changes rely on staff contacting the
  family until Milestone 6.
- Credentials are reference records; encrypted document upload and viewing are still deferred.
- No patient-facing complaint submission or clinical record view yet.
- All records carry a single administrator's attribution. Independent second-person review of
  sensitive decisions is a later clinical-governance item.
- The dashboard loads up to 200 rows per list without pagination. This is enough for a pilot; add
  server pagination before volume grows.
- Service price history is visible only through audit events, not a price-change screen.
- OpenAPI warnings are naming collisions, not errors.

## Deployment instructions

1. Deploy the code with the usual pipeline. No new environment variable is required.
2. Apply migrations: `./.venv/bin/python manage.py migrate` (adds `operations.0001_initial`).
3. Collect static files and restart the application and Celery workers as usual.
4. Confirm `/api/v1/health/` is healthy and `/api/docs/` shows the `/operations` routes.
5. Sign in as an administrator with a second factor and open Reports. The page must load without an
   error before the dashboard is announced to staff.
6. Staff procedure: record a payment only after the money is confirmed in the bank or M-Pesa
   statement, and write a refund reason that the family would recognise.

## Next milestone

Milestone 5 — M-Pesa Daraja: STK Push initiation, callback verification, idempotency, transaction
states, failed payments, reconciliation, refunds and receipts. The manual ledger added here becomes
the reconciliation target, and gateway data becomes the source of truth for payment state.
