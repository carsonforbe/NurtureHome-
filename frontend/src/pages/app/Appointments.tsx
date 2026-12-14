import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import { Alert, Badge, Button, EmptyState, Spinner } from '../../components/ui'
import { AlertTriangle, Calendar, Clock, CreditCard, MapPin, Phone, UserIcon } from '../../components/icons'
import { api, ApiError, type Appointment, type GatewayTransaction } from '../../lib/api'
import { formatDate, formatKes } from '../../lib/format'

function statusTone(status: string): 'sage' | 'gold' | 'emerald' | 'muted' {
  if (status === 'confirmed') return 'emerald'
  if (status === 'requested') return 'gold'
  return 'muted'
}

export default function Appointments() {
  const { user } = useAuth()
  const [appointments, setAppointments] = useState<Appointment[] | null>(null)
  const [error, setError] = useState('')
  const [cancelReference, setCancelReference] = useState<string | null>(null)
  const [reason, setReason] = useState('')
  const [busy, setBusy] = useState(false)
  const [actionError, setActionError] = useState('')
  const [payments, setPayments] = useState<GatewayTransaction[]>([])
  const [paying, setPaying] = useState('')
  const [paymentError, setPaymentError] = useState('')
  const [paymentNotice, setPaymentNotice] = useState('')
  const [checkingPayment, setCheckingPayment] = useState(false)

  async function load() {
    setError('')
    try {
      setAppointments(await api.appointments())
    } catch {
      setError('We could not load your appointments. Refresh the page to try again.')
    }
    try {
      setPayments(await api.myPayments())
    } catch {
      // Payment history is helpful but not required to see the appointments.
    }
  }

  useEffect(() => {
    if (user?.role === 'patient') void load()
  }, [user?.role])

  // PesaCore sends the payer back here with the transaction reference.
  useEffect(() => {
    if (user?.role !== 'patient') return
    const params = new URLSearchParams(window.location.search)
    const reference = params.get('reference') || params.get('trxref')
    if (!reference) return
    setCheckingPayment(true)
    setPaymentError('')
    api
      .verifyPayment(reference)
      .then(async (transaction) => {
        setPayments(await api.myPayments())
        setPaymentNotice(
          transaction.is_paid
            ? `Payment of ${formatKes(transaction.amount_kes)} received. Receipt ${transaction.reference}.`
            : 'The provider has not confirmed this payment yet. Check your payments page in a moment.',
        )
      })
      .catch(() =>
        setPaymentError(
          'We could not confirm the payment with the provider. Check your payments page in a moment.',
        ),
      )
      .finally(() => {
        setCheckingPayment(false)
        window.history.replaceState({}, '', '/app/appointments')
      })
  }, [user?.role])

  async function pay(appointment: Appointment) {
    setPaying(appointment.reference)
    setPaymentError('')
    setPaymentNotice('')
    try {
      const transaction = await api.initializePayment(appointment.reference)
      setPayments(await api.myPayments())
      setPaymentNotice(
        transaction.status === 'pending'
          ? `Approve the M-Pesa prompt on ${transaction.payer_phone || 'your phone'}, then check the status on the payments page. Reference ${transaction.reference}.`
          : 'The prompt did not start. Try again in a moment.',
      )
    } catch (caught) {
      setPaymentError(
        caught instanceof ApiError ? caught.message : 'Could not start the payment.',
      )
    } finally {
      setPaying('')
    }
  }

  const { upcoming, past } = useMemo(() => {
    const list = appointments || []
    return {
      upcoming: list
        .filter((item) => item.status === 'requested' || item.status === 'confirmed')
        .slice()
        .sort((a, b) => a.scheduled_date.localeCompare(b.scheduled_date)),
      past: list.filter((item) => item.status !== 'requested' && item.status !== 'confirmed'),
    }
  }, [appointments])

  if (!user) return null
  if (user.role !== 'patient') {
    return (
      <div className="space-y-6">
        <h1 className="font-display text-[2rem] text-forest-950">Appointments</h1>
        <Alert variant="info">
          Patient appointments appear in the patient portal. Nurse assignments arrive with the
          clinical workspace.
        </Alert>
      </div>
    )
  }

  async function cancel(reference: string) {
    setBusy(true)
    setActionError('')
    try {
      const updated = await api.cancelAppointment(reference, reason)
      setAppointments((current) =>
        (current || []).map((item) => (item.reference === reference ? updated : item)),
      )
      setCancelReference(null)
      setReason('')
    } catch (caught) {
      setActionError(
        caught instanceof ApiError ? caught.message : 'Could not cancel the appointment.',
      )
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="space-y-7">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">Your care</p>
          <h1 className="mt-2 font-display text-[2.1rem] leading-[1.08] tracking-[-0.02em] text-forest-950 sm:text-[2.5rem]">
            Appointments
          </h1>
          <p className="mt-2 max-w-xl text-[0.92rem] leading-relaxed text-muted">
            Your home visit requests, past visits and cancellations in one place.
          </p>
        </div>
        <Link
          to="/app/book"
          className="inline-flex h-11 items-center justify-center rounded-full bg-forest-900 px-5 text-[0.88rem] font-medium text-bone hover:bg-forest-800"
        >
          Book a visit
        </Link>
      </header>

      {error && (
        <div className="space-y-3">
          <Alert variant="error">{error}</Alert>
          <Button variant="secondary" size="sm" onClick={() => void load()}>
            Try again
          </Button>
        </div>
      )}
      {paymentError && <Alert variant="error">{paymentError}</Alert>}
      {paymentNotice && <Alert variant="success">{paymentNotice}</Alert>}
      {checkingPayment && (
        <div className="flex items-center gap-2 text-[0.84rem] text-muted">
          <Spinner className="h-4 w-4" /> Checking your payment with the provider…
        </div>
      )}

      {!appointments && !error && (
        <div className="flex items-center gap-3 py-10 text-sm text-muted">
          <Spinner className="h-5 w-5" /> Loading your appointments…
        </div>
      )}

      {appointments && appointments.length === 0 && (
        <EmptyState
          title="No appointments yet"
          description="When you request a home visit, it will appear here with its status and reference."
          action={
            <Link
              to="/app/book"
              className="inline-flex h-10 items-center rounded-full bg-forest-900 px-4 text-[0.82rem] font-medium text-bone"
            >
              Request your first visit
            </Link>
          }
        />
      )}

      {upcoming.length > 0 && (
        <section>
          <h2 className="text-[0.7rem] font-semibold uppercase tracking-[0.18em] text-muted">
            Upcoming and requested
          </h2>
          <div className="mt-3 space-y-3">
            {upcoming.map((appointment) => (
              <article
                key={appointment.reference}
                className="rounded-3xl bg-white p-5 ring-1 ring-forest-950/[0.07] sm:p-6"
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge tone={statusTone(appointment.status)}>{appointment.status_label}</Badge>
                      <span className="font-mono text-[0.7rem] text-muted">
                        {appointment.reference}
                      </span>
                    </div>
                    <h3 className="mt-2 font-display text-[1.4rem] leading-tight text-forest-950">
                      {appointment.service_name}
                    </h3>
                    <p className="mt-1 text-[0.84rem] text-muted">
                      for {appointment.recipient.full_name}
                    </p>
                  </div>
                  <div className="text-right">
                    <p className="font-display text-xl text-forest-950">
                      {formatKes(appointment.total_kes)}
                    </p>
                    <p className="text-[0.72rem] text-muted">
                      {appointment.status === 'requested' ? 'Awaiting confirmation' : 'Confirmed'}
                    </p>
                  </div>
                </div>

                <div className="mt-4 grid gap-2.5 rounded-2xl bg-sage-50/80 p-4 text-[0.82rem] text-forest-900/85 sm:grid-cols-2">
                  <p className="flex items-start gap-2">
                    <Calendar className="mt-0.5 h-4 w-4 shrink-0 text-forest-600" />
                    {formatDate(appointment.scheduled_date)}
                  </p>
                  <p className="flex items-start gap-2">
                    <Clock className="mt-0.5 h-4 w-4 shrink-0 text-forest-600" />
                    {appointment.time_window_label}
                  </p>
                  <p className="flex items-start gap-2">
                    <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-forest-600" />
                    {appointment.address_line1}
                    {appointment.address_line2 ? `, ${appointment.address_line2}` : ''} ·{' '}
                    {appointment.area_name}
                  </p>
                  <p className="flex items-start gap-2">
                    <UserIcon className="mt-0.5 h-4 w-4 shrink-0 text-forest-600" />
                    {appointment.recipient.full_name}
                  </p>
                </div>

                {appointment.patient_notes && (
                  <p className="mt-3 text-[0.8rem] leading-relaxed text-muted">
                    <span className="font-medium text-forest-900">Your notes: </span>
                    {appointment.patient_notes}
                  </p>
                )}

                {(appointment.nurse_name || appointment.visit_status_label) && (
                  <div className="mt-3 flex flex-wrap items-center gap-2 rounded-xl bg-sage-50 px-3 py-2.5 text-[0.78rem] text-forest-900/85">
                    <UserIcon className="h-3.5 w-3.5 text-forest-600" />
                    {appointment.nurse_name ? (
                      <span>
                        Your nurse: <strong className="font-medium">{appointment.nurse_name}</strong>
                      </span>
                    ) : (
                      <span>Nurse assignment pending</span>
                    )}
                    {appointment.visit_status_label && (
                      <Badge tone={appointment.visit_status === 'in_progress' ? 'emerald' : 'sage'}>
                        {appointment.visit_status_label}
                      </Badge>
                    )}
                  </div>
                )}

                <div className="mt-3 flex flex-wrap items-center gap-x-3 gap-y-2 rounded-xl bg-white px-3 py-2.5 text-[0.78rem] text-forest-900/85 ring-1 ring-forest-900/[0.07]">
                  <Phone className="h-4 w-4 shrink-0 text-forest-600" />
                  <span>No text message? Call instead.</span>
                  {appointment.nurse_phone && (
                    <a
                      href={`tel:${appointment.nurse_phone}`}
                      className="inline-flex items-center gap-1.5 rounded-full bg-forest-900 px-3 py-1.5 text-[0.76rem] font-medium text-bone hover:bg-forest-800"
                    >
                      Call {appointment.nurse_name || 'your nurse'}
                    </a>
                  )}
                  {appointment.office_phone && (
                    <a
                      href={`tel:${appointment.office_phone}`}
                      className="inline-flex items-center gap-1.5 rounded-full border border-forest-900/15 px-3 py-1.5 text-[0.76rem] font-medium text-forest-900 hover:bg-sage-50"
                    >
                      Call the office
                    </a>
                  )}
                </div>

                {(() => {
                  const paid = payments
                    .filter(
                      (item) =>
                        item.appointment_reference === appointment.reference && item.is_paid,
                    )
                    .reduce(
                      (total, item) =>
                        total + Number(item.amount_kes) - Number(item.refunded_amount_kes),
                      0,
                    )
                  const due = Math.max(Number(appointment.total_kes) - paid, 0)
                  return (
                    <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl bg-white px-3 py-2.5 ring-1 ring-forest-900/[0.07]">
                      <p className="flex items-center gap-2 text-[0.78rem] text-forest-900/85">
                        <CreditCard className="h-4 w-4 text-forest-600" />
                        {due === 0
                          ? 'Paid in full'
                          : paid > 0
                            ? `Part paid · ${formatKes(paid)} received, ${formatKes(due)} due`
                            : `${formatKes(due)} due`}
                      </p>
                      {due > 0 && (
                        <Button
                          size="sm"
                          loading={paying === appointment.reference}
                          onClick={() => void pay(appointment)}
                        >
                          Pay {formatKes(due)}
                        </Button>
                      )}
                    </div>
                  )
                })()}

                <div className="mt-4 flex flex-wrap items-center justify-between gap-2">
                  <p className="text-[0.72rem] text-muted">
                    Requested {new Date(appointment.created_at).toLocaleDateString('en-GB')}
                  </p>
                  {cancelReference === appointment.reference ? (
                    <div className="w-full rounded-2xl border border-red-100 bg-red-50/60 p-3">
                      <p className="text-[0.8rem] font-medium text-red-900">
                        Cancel this appointment?
                      </p>
                      <input
                        className="field-input mt-2 bg-white py-2 text-[0.82rem]"
                        placeholder="Reason (optional)"
                        value={reason}
                        onChange={(event) => setReason(event.target.value)}
                        maxLength={300}
                      />
                      {actionError && <p className="mt-1.5 text-[0.78rem] text-red-700">{actionError}</p>}
                      <div className="mt-2 flex gap-2">
                        <Button
                          type="button"
                          variant="danger"
                          size="sm"
                          loading={busy}
                          onClick={() => void cancel(appointment.reference)}
                        >
                          Confirm cancellation
                        </Button>
                        <Button
                          type="button"
                          variant="ghost"
                          size="sm"
                          onClick={() => {
                            setCancelReference(null)
                            setActionError('')
                          }}
                        >
                          Keep appointment
                        </Button>
                      </div>
                    </div>
                  ) : (
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      onClick={() => {
                        setCancelReference(appointment.reference)
                        setActionError('')
                      }}
                    >
                      Cancel appointment
                    </Button>
                  )}
                </div>
              </article>
            ))}
          </div>
        </section>
      )}

      {past.length > 0 && (
        <section>
          <h2 className="text-[0.7rem] font-semibold uppercase tracking-[0.18em] text-muted">
            History
          </h2>
          <div className="mt-3 space-y-2">
            {past.map((appointment) => (
              <div
                key={appointment.reference}
                className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-white/70 px-4 py-3 ring-1 ring-forest-950/[0.06]"
              >
                <div>
                  <p className="text-[0.85rem] font-medium text-forest-950">
                    {appointment.service_name}
                  </p>
                  <p className="text-[0.74rem] text-muted">
                    {formatDate(appointment.scheduled_date)} · {appointment.recipient.full_name} ·{' '}
                    {appointment.reference}
                    {appointment.nurse_name ? ` · Nurse ${appointment.nurse_name}` : ''}
                  </p>
                </div>
                <Badge tone="muted">{appointment.status_label}</Badge>
              </div>
            ))}
          </div>
        </section>
      )}

      <div className="rounded-2xl border border-amber-200 bg-amber-50/70 p-4">
        <div className="flex gap-3">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-800" />
          <p className="text-[0.78rem] leading-relaxed text-amber-900/80">
            Home visits are planned care, not emergency care. For urgent symptoms call 999 or 112.
          </p>
        </div>
      </div>
    </div>
  )
}
