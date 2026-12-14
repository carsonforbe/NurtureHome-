import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Alert, Badge, Button, EmptyState, PageLoader } from '../../components/ui'
import { api, type GatewayTransaction } from '../../lib/api'
import { formatDateTime, formatKes } from '../../lib/format'

function tone(status: string): 'sage' | 'gold' | 'emerald' | 'muted' {
  if (status === 'succeeded') return 'emerald'
  if (status === 'pending' || status === 'initialized') return 'gold'
  if (status === 'partially_refunded') return 'sage'
  return 'muted'
}

export default function Payments() {
  const [payments, setPayments] = useState<GatewayTransaction[] | null>(null)
  const [error, setError] = useState('')
  const [checking, setChecking] = useState('')

  function load() {
    setError('')
    api
      .myPayments()
      .then(setPayments)
      .catch(() => setError('We could not load your payments. Refresh the page to try again.'))
  }

  useEffect(() => {
    load()
  }, [])

  async function check(reference: string) {
    setChecking(reference)
    setError('')
    try {
      const updated = await api.verifyPayment(reference)
      setPayments((current) =>
        (current || []).map((item) => (item.reference === updated.reference ? updated : item)),
      )
    } catch {
      setError('We could not check this payment with the provider. Try again in a moment.')
    } finally {
      setChecking('')
    }
  }

  if (!payments && !error) return <PageLoader label="Loading your payments" />

  const paid = (payments || [])
    .filter((item) => item.is_paid)
    .reduce((total, item) => total + Number(item.amount_kes) - Number(item.refunded_amount_kes), 0)

  return (
    <div className="space-y-6">
      <header>
        <p className="eyebrow">Your care</p>
        <h1 className="mt-2 font-display text-[2.1rem] leading-[1.08] tracking-[-0.02em] text-forest-950 sm:text-[2.5rem]">
          Payments and receipts
        </h1>
        <p className="mt-2 max-w-2xl text-[0.92rem] leading-relaxed text-muted">
          M-Pesa payments, each with its M-Pesa receipt number.
        </p>
      </header>

      {error && <Alert variant="error">{error}</Alert>}

      <div className="rounded-2xl bg-forest-900 p-5 text-bone">
        <p className="text-[0.68rem] font-semibold uppercase tracking-[0.14em] text-sage-300">
          Paid after refunds
        </p>
        <p className="mt-1 font-display text-2xl">{formatKes(paid)}</p>
      </div>

      {payments && payments.length === 0 && (
        <EmptyState
          title="No online payments yet"
          description="Pay for a requested visit from the appointments page. The receipt appears here."
          action={
            <Link
              to="/app/appointments"
              className="inline-flex h-10 items-center rounded-full bg-forest-900 px-4 text-[0.82rem] font-medium text-bone"
            >
              Go to appointments
            </Link>
          }
        />
      )}

      <div className="space-y-3">
        {(payments || []).map((payment) => (
          <article key={payment.id} className="rounded-3xl bg-white p-5 ring-1 ring-forest-950/[0.07]">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={tone(payment.status)}>{payment.status_label}</Badge>
                  <span className="font-mono text-[0.7rem] text-muted">{payment.reference}</span>
                </div>
                <h2 className="mt-2 font-display text-lg text-forest-950">
                  {formatKes(payment.amount_kes)} · {payment.service_name}
                </h2>
                <p className="text-[0.82rem] text-muted">
                  Visit {payment.appointment_reference} · {payment.recipient_name}
                </p>
                <p className="mt-1 text-[0.78rem] text-muted">
                  {payment.paid_at
                    ? `Paid ${formatDateTime(payment.paid_at)}`
                    : `Started ${formatDateTime(payment.initiated_at)}`}
                  {payment.payer_phone ? ` · ${payment.payer_phone}` : ''}
                  {Number(payment.refunded_amount_kes) > 0
                    ? ` · ${formatKes(payment.refunded_amount_kes)} refunded`
                    : ''}
                </p>
                {payment.failure_reason && (
                  <p className="mt-1 text-[0.78rem] text-amber-800">{payment.failure_reason}</p>
                )}
              </div>
              <div className="flex flex-col items-end gap-2">
                {payment.is_paid && (
                  <span className="rounded-xl bg-sage-50 px-3 py-2 text-right text-[0.74rem] text-forest-900">
                    M-Pesa receipt {payment.receipt || payment.provider_payment_id}
                    <span className="mt-0.5 block text-muted">
                      Net {formatKes(Number(payment.amount_kes) - Number(payment.refunded_amount_kes))}
                    </span>
                  </span>
                )}
                {(payment.status === 'pending' || payment.status === 'initialized') && (
                  <>
                    {payment.authorization_url && (
                      <a
                        href={payment.authorization_url}
                        className="inline-flex h-9 items-center rounded-full bg-forest-900 px-4 text-[0.8rem] font-medium text-bone"
                      >
                        Continue payment
                      </a>
                    )}
                    <Button
                      variant="secondary"
                      size="sm"
                      loading={checking === payment.reference}
                      onClick={() => void check(payment.reference)}
                    >
                      Check status
                    </Button>
                  </>
                )}
                {(payment.status === 'failed' || payment.status === 'abandoned') && (
                  <Link
                    to="/app/appointments"
                    className="text-[0.8rem] font-medium text-forest-800 hover:underline"
                  >
                    Try again from appointments
                  </Link>
                )}
              </div>
            </div>
          </article>
        ))}
      </div>

      <div className="rounded-2xl border border-forest-900/10 bg-sage-50/60 p-4 text-[0.78rem] leading-relaxed text-forest-900/80">
        PesaCore carries the M-Pesa request. The money goes straight to the Nurture Homecare
        till or bank account, and staff cannot change a payment record by hand.
      </div>
    </div>
  )
}
