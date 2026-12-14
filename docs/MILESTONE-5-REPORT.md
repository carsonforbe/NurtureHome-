# Milestone 5 report — Paystack payments and in-app notifications

**Status: complete.** Date: 13 December 2026. Synthetic data only.

Milestone 5 was planned around M-Pesa Daraja. On instruction it was delivered with **Paystack** as
the payment gateway instead. The acceptance criteria were kept: payment state comes only from
verified provider data, duplicate callbacks are harmless, and reconciliation matches bookings,
payments and ledger entries. In-app notifications and list pagination were also delivered in this
milestone.

## What the milestone adds

### Online payments

- **Start a checkout.** A patient pays the unpaid balance of their own active appointment. The
  server computes the amount from the ledger and snapshots it on a gateway transaction. A checkout
  started in the last 30 minutes for the same balance is reused, so double taps do not create a
  second attempt.
- **Hosted checkout.** Paystack hosts the card and mobile money page. The API returns the
  authorisation URL and never sees card details.
- **Verify on return.** The payer comes back with a reference and the client asks the server to
  verify it with Paystack. The reply is stored only if the reference, amount and currency match.
- **Webhook.** `POST /api/v1/payments/webhook/paystack` accepts Paystack events only with a valid
  `X-Paystack-Signature` HMAC-SHA512 over the raw body. Events are keyed uniquely, so a replay
  returns 200 and changes nothing.
- **One ledger.** The first success writes a single `operations.Payment` row with method `paystack`
  and the provider reference as the receipt number. Reports, customer totals and receipts read the
  same ledger as hand-recorded money.
- **Failed and abandoned payments.** A declined or abandoned checkout is recorded with the provider
  reason. It credits nothing. A new checkout can be started later.
- **Reconciliation.** An administrator can re-check one transaction, or up to 25 unfinished
  transactions from the last 7 days, against Paystack. The dashboard reports how many were checked,
  changed and could not be checked.
- **Refunds.** An administrator sends a refund with a reason. The server calls Paystack first; only
  an accepted refund updates the transaction, the ledger and the patient feed. The hand-recorded
  refund route refuses gateway rows with `409 gateway_refund_required`.
- **Receipts.** The patient payments page shows each transaction with its receipt reference, the
  amount, any refund and the net amount.
- **Off by default.** Without `PAYSTACK_SECRET_KEY`, initialise and refund answer
  `503 gateway_unconfigured` with a plain message. The system never simulates a payment.

### In-app notifications

- A private feed per account with an unread count, a bell in the portal header, a dropdown of the
  newest items, a full page, mark-one-read and mark-all-read.
- Created on the server for: visit requested, nurse assigned (nurse and family), visit confirmed,
  moved or cancelled, payment received, refund sent, credential reviewed, nurse verification and
  complaint decisions.
- Messages are short and exclude clinical detail. The feed keeps the newest 200 rows per account.

### Pagination

The fixed 200-row cut on administrator lists is gone. These routes now return a page envelope with
`count`, `page`, `page_size`, `pages`, `next`, `previous` and `results`:

- operations appointments
- customers
- credential queue
- complaints
- ledger payments
- Paystack transactions

`page_size` is capped at 100. The dashboard shows "Load more" with the shown and total counts. The
bookings "Active" tab now filters on the server, so it no longer hid records beyond the first page.

## Files

Backend:

- `apps/payments/`: `models.py`, `paystack.py`, `services.py`, `serializers.py`, `views.py`,
  `urls.py`, `admin.py`, `migrations/0001_initial.py`, `tests/test_payments.py`.
- `apps/notifications/`: `models.py`, `services.py`, `serializers.py`, `views.py`, `urls.py`,
  `admin.py`, `migrations/0001_initial.py`, `tests/test_notifications.py`.
- `apps/core/pagination.py`: shared `paginate` helper.
- `apps/operations/`: `models.py` (Paystack method, ledger link), `services.py` (notifications,
  provider-only refunds, public reference helper), `views.py` and `urls.py` (pagination and gateway
  admin routes), `migrations/0002_payment_gateway_transaction_alter_payment_method.py`.
- `apps/bookings/services.py` and `views.py`, `apps/nurses/services.py`: notification hooks.
- `config/settings/base.py`, `config/urls.py`, `.env.example`: app registration and Paystack
  settings.

Frontend:

- `src/lib/api.ts`: page envelope, payment, gateway and notification types and calls.
- `src/components/NotificationBell.tsx`, `src/components/LoadMore.tsx`.
- `src/pages/app/Notifications.tsx`, `src/pages/app/Payments.tsx`.
- `src/pages/app/Appointments.tsx`: unpaid balance, Pay button, return-from-checkout verification.
- `src/pages/admin/Payments.tsx`: gateway transactions, reconcile, provider refunds, paged ledger.
- `src/pages/admin/{Bookings,Assignments,Customers,Complaints,Nurses}.tsx`: paged lists.
- `src/components/AppShell.tsx`, `src/App.tsx`, `src/components/icons.tsx`: bell, routes, nav.

## Database changes

| Migration | Change |
| --- | --- |
| `payments.0001_initial` | `gatewaytransaction`, `paymentevent`, `refundrequest` |
| `notifications.0001_initial` | `notification` |
| `operations.0002_payment_gateway_transaction_alter_payment_method` | `payment.gateway_transaction` one-to-one link; `paystack` payment method |

No existing row was rewritten. All new columns are nullable or defaulted.

## Endpoints

Patient: `POST /payments/initialize`, `GET /payments/`, `GET /payments/{reference}`,
`POST /payments/{reference}/verify`. Public webhook: `POST /payments/webhook/paystack`.
Notifications: `GET /notifications/`, `GET /notifications/unread-count`,
`POST /notifications/{id}/read`, `POST /notifications/read-all`.
Administrator: `GET /operations/payments/transactions`,
`POST /operations/payments/transactions/{id}/reconcile`,
`POST /operations/payments/transactions/reconcile`,
`POST /operations/payments/transactions/{id}/refund`.
See [API](API.md) for bodies and errors.

## Checks run

- Backend suite: **166 tests pass**, including 19 new payment and notification tests.
- `manage.py check`: clean. No migration drift (`makemigrations --check`).
- OpenAPI generation: **0 errors, 17 warnings** (operation ID naming only).
- Frontend: `npm run build` passes.
- Browser, admin: payments page shows report totals, the gateway section, filters, reconciliation
  ("Checked 0 open payments…"), and the paged ledger with the existing partly refunded payment.
- Browser, patient: a reschedule by the administrator produced one "Visit moved" notification with
  an unread badge; the bell dropdown, notifications page, mark-all-read and the payments empty state
  all worked. The Pay button showed the correct amount (KES 4,850) and the 503 "not switched on
  yet" message, because no Paystack key is configured in this workspace.
- No horizontal overflow on the new patient pages at 360 px, or on the administrator payments page.

## Not verified by hand

- A real Paystack checkout, real webhook and real refund. Tests use a stubbed provider; this
  workspace has no secret key.
- Reading a ledger row created by a live payment in the browser. Tests cover the ledger write,
  amount mismatch, duplicate webhook, reconcile and refund paths.
- Pagination beyond one page. Tests cover the envelope, page two and the page-size cap; the demo
  data has too few rows to click "Load more".

## Outstanding issues and limits

- Email and SMS are not sent. A patient who is not signed in will not see an in-app notification.
  Staff must still telephone families for urgent changes until Milestone 6.
- Receipts are portal views, not PDFs.
- Paystack refunds are recorded as accepted by the provider; settlement can take days and is shown
  as the provider status, not as a bank confirmation.
- The webhook has no replay-window check beyond the unique event key and signature. Add an
  idempotency window in production hardening.
- Lists are paged, but there is no free-text jump to a page and no export.
- Redis, Celery workers, SMTP, TLS termination and a real host are still absent locally.

## Deployment steps

1. Set the environment values before starting the API:
   - `PAYSTACK_SECRET_KEY` and `PAYSTACK_PUBLIC_KEY` from the Paystack dashboard.
   - `PAYSTACK_CALLBACK_URL` to the public patient appointments page.
   - `PAYSTACK_BASE_URL` stays `https://api.paystack.co` unless a proxy is required.
2. In the Paystack dashboard, set the webhook URL to
   `https://<api-host>/api/v1/payments/webhook/paystack` and enable charge and refund events.
3. Run `python manage.py migrate` for the three new migrations.
4. Run the checks: `pytest`, `npm run build`, `manage.py spectacular`.
5. Make one small test payment on the Paystack test account, confirm the ledger row, the patient
   notification and a part refund, then switch to live keys.
6. Keep the secret key in a secret manager. Rotating it invalidates webhook signatures until the
   dashboard is updated.

## Next milestone

Milestone 6: email and SMS templates and queues, reminders, notification preferences, location
capture and navigation support, and service-area rules. In-app notifications from this milestone
become one channel among several.
