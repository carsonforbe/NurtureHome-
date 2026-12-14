import { useEffect, useState } from 'react'
import { useAuth } from '../../context/AuthContext'
import { Alert, Badge, Button, EmptyState, Spinner } from '../../components/ui'
import LoadMore from '../../components/LoadMore'
import {
  api,
  ApiError,
  type AdminPayment,
  type AdminReport,
  type GatewayTransaction,
} from '../../lib/api'
import { formatDate, formatDateTime, formatKes } from '../../lib/format'

const methods = [
  ['cash', 'Cash'],
  ['bank_transfer', 'Bank transfer'],
  ['mpesa_manual', 'M-Pesa (recorded by hand)'],
] as const

const gatewayFilters = [
  ['all', 'All'],
  ['pending', 'Awaiting payment'],
  ['succeeded', 'Paid'],
  ['failed', 'Failed'],
] as const

function gatewayTone(status: string): 'sage' | 'gold' | 'emerald' | 'muted' {
  if (status === 'succeeded') return 'emerald'
  if (status === 'pending' || status === 'initialized') return 'gold'
  if (status === 'partially_refunded') return 'sage'
  return 'muted'
}

export default function Payments() {
  const { user } = useAuth()
  const [payments, setPayments] = useState<AdminPayment[] | null>(null)
  const [paymentTotal, setPaymentTotal] = useState(0)
  const [paymentPage, setPaymentPage] = useState(1)
  const [loadingMorePayments, setLoadingMorePayments] = useState(false)
  const [money, setMoney] = useState<AdminReport['money'] | null>(null)

  const [transactions, setTransactions] = useState<GatewayTransaction[] | null>(null)
  const [transactionTotal, setTransactionTotal] = useState(0)
  const [transactionPage, setTransactionPage] = useState(1)
  const [loadingMoreTransactions, setLoadingMoreTransactions] = useState(false)
  const [gatewayFilter, setGatewayFilter] = useState<(typeof gatewayFilters)[number][0]>('all')

  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState('')
  const [form, setForm] = useState({
    appointment_reference: '',
    amount_kes: '',
    method: 'cash',
    receipt_number: '',
  })
  const [refund, setRefund] = useState({ id: '', amount: '', reason: '' })
  const [gatewayRefund, setGatewayRefund] = useState({ id: '', amount: '', reason: '' })

  function loadPayments(nextPage = 1) {
    return api
      .adminPayments({ page: nextPage, page_size: 25 })
      .then((result) => {
        setPayments((current) =>
          nextPage === 1 || !current ? result.results : [...current, ...result.results],
        )
        setPaymentTotal(result.count)
        setPaymentPage(result.page)
      })
      .catch(() => setError('We could not load payments. Refresh the page to try again.'))
  }

  function loadTransactions(nextPage = 1, status = gatewayFilter) {
    return api
      .adminTransactions({
        page: nextPage,
        page_size: 25,
        status: status === 'all' ? undefined : status,
      })
      .then((result) => {
        setTransactions((current) =>
          nextPage === 1 || !current ? result.results : [...current, ...result.results],
        )
        setTransactionTotal(result.count)
        setTransactionPage(result.page)
      })
      .catch(() => setError('We could not load gateway transactions.'))
  }

  useEffect(() => {
    if (user?.role !== 'admin') return
    void loadPayments()
    void api
      .adminReport()
      .then((report) => setMoney(report.money))
      .catch(() => undefined)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.role])

  useEffect(() => {
    if (user?.role !== 'admin') return
    void loadTransactions(1, gatewayFilter)
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.role, gatewayFilter])

  if (!user) return null
  if (user.role !== 'admin') {
    return (
      <div className="space-y-6">
        <h1 className="font-display text-[2rem] text-forest-950">Payments</h1>
        <Alert variant="info">Only administrators can record payments.</Alert>
      </div>
    )
  }

  async function record(event: React.FormEvent) {
    event.preventDefault()
    setBusy('record')
    setActionError('')
    try {
      const created = await api.recordPayment({
        appointment_reference: form.appointment_reference.trim(),
        amount_kes: form.amount_kes,
        method: form.method,
        receipt_number: form.receipt_number.trim(),
      })
      setPayments((current) => [created, ...(current || [])])
      setPaymentTotal((current) => current + 1)
      setNotice(`${formatKes(created.amount_kes)} recorded against ${created.appointment_reference}.`)
      setForm({ appointment_reference: '', amount_kes: '', method: 'cash', receipt_number: '' })
      void api.adminReport().then((report) => setMoney(report.money)).catch(() => undefined)
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught.message : 'Could not record the payment.')
    } finally {
      setBusy('')
    }
  }

  async function submitRefund(payment: AdminPayment) {
    setBusy(payment.id)
    setActionError('')
    try {
      const updated = await api.refundPayment(payment.id, refund.amount, refund.reason.trim())
      setPayments((current) =>
        (current || []).map((item) => (item.id === updated.id ? updated : item)),
      )
      setNotice(`${formatKes(updated.refunded_amount_kes)} refunded on ${updated.reference}.`)
      setRefund({ id: '', amount: '', reason: '' })
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught.message : 'Could not refund this payment.')
    } finally {
      setBusy('')
    }
  }

  async function reconcile(transaction: GatewayTransaction) {
    setBusy(transaction.id)
    setActionError('')
    try {
      const updated = await api.reconcileTransaction(transaction.id)
      setTransactions((current) =>
        (current || []).map((item) => (item.id === updated.id ? updated : item)),
      )
      setNotice(`${updated.reference} is now ${updated.status_label.toLowerCase()}.`)
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught.message : 'Could not check this payment.')
    } finally {
      setBusy('')
    }
  }

  async function reconcileAll() {
    setBusy('reconcile-all')
    setActionError('')
    try {
      const result = await api.reconcileAllTransactions()
      setNotice(
        `Checked ${result.checked} open payments. ${result.changed} changed, ${result.errors} could not be checked.`,
      )
      await loadTransactions(1, gatewayFilter)
    } catch (caught) {
      setActionError(
        caught instanceof ApiError ? caught.message : 'Could not run the reconciliation.',
      )
    } finally {
      setBusy('')
    }
  }

  async function refundGateway(transaction: GatewayTransaction) {
    setBusy(transaction.id)
    setActionError('')
    try {
      const result = await api.refundTransaction(
        transaction.id,
        gatewayRefund.amount,
        gatewayRefund.reason.trim(),
      )
      setTransactions((current) =>
        (current || []).map((item) =>
          item.id === result.transaction.id ? result.transaction : item,
        ),
      )
      setNotice(
        `${formatKes(result.refund.amount_kes)} refund recorded on ${transaction.reference}. Send the money back from the till or bank account.`,
      )
      setGatewayRefund({ id: '', amount: '', reason: '' })
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught.message : 'Could not send this refund.')
    } finally {
      setBusy('')
    }
  }

  return (
    <div className="space-y-6">
      <header>
        <p className="eyebrow">Operations</p>
        <h1 className="mt-2 font-display text-[2.1rem] leading-[1.08] tracking-[-0.02em] text-forest-950 sm:text-[2.5rem]">
          Payments and refunds
        </h1>
        <p className="mt-2 max-w-2xl text-[0.92rem] leading-relaxed text-muted">
          M-Pesa payments arrive through PesaCore. Cash and bank transfers are entered by hand.
          Every refund needs a reason and an audit trail.
        </p>
      </header>

      {error && <Alert variant="error">{error}</Alert>}
      {actionError && <Alert variant="error">{actionError}</Alert>}
      {notice && <Alert variant="success">{notice}</Alert>}

      <section className="grid gap-3 sm:grid-cols-3">
        <div className="rounded-2xl bg-white p-4 ring-1 ring-forest-950/[0.07]">
          <p className="text-[0.68rem] uppercase tracking-[0.14em] text-muted">Recorded</p>
          <p className="mt-1 font-display text-xl text-forest-950">
            {money ? formatKes(money.recorded_kes) : '—'}
          </p>
        </div>
        <div className="rounded-2xl bg-white p-4 ring-1 ring-forest-950/[0.07]">
          <p className="text-[0.68rem] uppercase tracking-[0.14em] text-muted">Refunded</p>
          <p className="mt-1 font-display text-xl text-forest-950">
            {money ? formatKes(money.refunded_kes) : '—'}
          </p>
        </div>
        <div className="rounded-2xl bg-forest-900 p-4 text-bone">
          <p className="text-[0.68rem] uppercase tracking-[0.14em] text-sage-300">Net received</p>
          <p className="mt-1 font-display text-xl">{money ? formatKes(money.net_kes) : '—'}</p>
        </div>
      </section>

      <section className="space-y-3" aria-label="Gateway transactions">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-display text-xl text-forest-950">M-Pesa (PesaCore)</h2>
            <p className="text-[0.8rem] text-muted">
              {transactionTotal} transaction{transactionTotal === 1 ? '' : 's'} · state comes only
              from PesaCore
            </p>
          </div>
          <Button
            variant="secondary"
            size="sm"
            loading={busy === 'reconcile-all'}
            onClick={() => void reconcileAll()}
          >
            Reconcile open payments
          </Button>
        </div>

        <div className="flex flex-wrap gap-2">
          {gatewayFilters.map(([value, label]) => (
            <button
              key={value}
              type="button"
              onClick={() => setGatewayFilter(value)}
              className={`rounded-full px-3.5 py-2 text-[0.78rem] font-medium transition ${
                gatewayFilter === value
                  ? 'bg-forest-900 text-bone'
                  : 'bg-white text-forest-950/65 ring-1 ring-inset ring-forest-900/10'
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {!transactions && !error && (
          <div className="flex items-center gap-3 py-6 text-sm text-muted">
            <Spinner className="h-5 w-5" /> Loading transactions…
          </div>
        )}

        {transactions && transactions.length === 0 && (
          <EmptyState
            title="No gateway transactions in this view"
            description="When a patient pays online, the transaction appears here for reconciliation."
          />
        )}

        <div className="space-y-3">
          {(transactions || []).map((transaction) => (
            <article
              key={transaction.id}
              className="rounded-3xl bg-white p-5 ring-1 ring-forest-950/[0.07]"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={gatewayTone(transaction.status)}>{transaction.status_label}</Badge>
                    <span className="font-mono text-[0.7rem] text-muted">
                      {transaction.reference}
                    </span>
                    {transaction.channel && <Badge tone="muted">{transaction.channel}</Badge>}
                  </div>
                  <h3 className="mt-2 font-display text-lg text-forest-950">
                    {formatKes(transaction.amount_kes)} · {transaction.service_name}
                  </h3>
                  <p className="text-[0.82rem] text-muted">
                    {transaction.appointment_reference} · {transaction.recipient_name} ·{' '}
                    {transaction.payer_email}
                  </p>
                  <p className="mt-1 text-[0.78rem] text-muted">
                    Started {formatDateTime(transaction.initiated_at)}
                    {transaction.paid_at ? ` · paid ${formatDateTime(transaction.paid_at)}` : ''}
                    {Number(transaction.refunded_amount_kes) > 0
                      ? ` · ${formatKes(transaction.refunded_amount_kes)} refunded`
                      : ''}
                  </p>
                  {transaction.failure_reason && (
                    <p className="mt-1 text-[0.78rem] text-amber-800">
                      {transaction.failure_reason}
                    </p>
                  )}
                </div>
                <div className="flex flex-wrap gap-2">
                  <Button
                    variant="secondary"
                    size="sm"
                    loading={busy === transaction.id}
                    onClick={() => void reconcile(transaction)}
                  >
                    Check with PesaCore
                  </Button>
                </div>
              </div>

              {['succeeded', 'partially_refunded'].includes(transaction.status) && (
                <div className="mt-4 grid gap-2 border-t border-forest-900/[0.07] pt-3 sm:grid-cols-3">
                  <input
                    className="field-input py-2 text-[0.82rem]"
                    placeholder="Refund amount"
                    aria-label={`Refund amount for ${transaction.reference}`}
                    inputMode="decimal"
                    value={gatewayRefund.id === transaction.id ? gatewayRefund.amount : ''}
                    onChange={(event) =>
                      setGatewayRefund({
                        id: transaction.id,
                        amount: event.target.value,
                        reason: gatewayRefund.reason,
                      })
                    }
                  />
                  <input
                    className="field-input py-2 text-[0.82rem]"
                    placeholder="Refund reason"
                    aria-label={`Refund reason for ${transaction.reference}`}
                    value={gatewayRefund.id === transaction.id ? gatewayRefund.reason : ''}
                    onChange={(event) =>
                      setGatewayRefund({
                        id: transaction.id,
                        amount: gatewayRefund.amount,
                        reason: event.target.value,
                      })
                    }
                  />
                  <Button
                    variant="danger"
                    size="sm"
                    loading={busy === transaction.id}
                    onClick={() => void refundGateway(transaction)}
                  >
                    Record refund
                  </Button>
                </div>
              )}
            </article>
          ))}
        </div>

        {transactions && (
          <LoadMore
            shown={transactions.length}
            total={transactionTotal}
            loading={loadingMoreTransactions}
            onClick={() => {
              setLoadingMoreTransactions(true)
              void loadTransactions(transactionPage + 1, gatewayFilter).finally(() =>
                setLoadingMoreTransactions(false),
              )
            }}
          />
        )}
      </section>

      <section className="rounded-3xl bg-white p-5 ring-1 ring-forest-950/[0.07] sm:p-6">
        <h2 className="font-display text-xl text-forest-950">Record money received by hand</h2>
        <form className="mt-4 grid gap-3 sm:grid-cols-2 lg:grid-cols-5" onSubmit={record}>
          <input
            className="field-input py-2.5 text-[0.84rem]"
            placeholder="Appointment reference"
            aria-label="Appointment reference"
            required
            value={form.appointment_reference}
            onChange={(event) => setForm({ ...form, appointment_reference: event.target.value })}
          />
          <input
            className="field-input py-2.5 text-[0.84rem]"
            placeholder="Amount in KES"
            aria-label="Amount in KES"
            inputMode="decimal"
            required
            value={form.amount_kes}
            onChange={(event) => setForm({ ...form, amount_kes: event.target.value })}
          />
          <select
            className="field-input py-2.5 text-[0.84rem]"
            aria-label="Payment method"
            value={form.method}
            onChange={(event) => setForm({ ...form, method: event.target.value })}
          >
            {methods.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
          <input
            className="field-input py-2.5 text-[0.84rem]"
            placeholder="Receipt number (optional)"
            aria-label="Receipt number"
            value={form.receipt_number}
            onChange={(event) => setForm({ ...form, receipt_number: event.target.value })}
          />
          <Button type="submit" size="sm" loading={busy === 'record'}>
            Record payment
          </Button>
        </form>
      </section>

      <section className="space-y-3" aria-label="Payment ledger">
        <h2 className="font-display text-xl text-forest-950">Payment ledger</h2>

        {!payments && !error && (
          <div className="flex items-center gap-3 py-6 text-sm text-muted">
            <Spinner className="h-5 w-5" /> Loading payments…
          </div>
        )}

        {payments && payments.length === 0 && (
          <EmptyState
            title="No payments recorded"
            description="Record the first payment against a confirmed or completed visit."
          />
        )}

        <div className="space-y-3">
          {(payments || []).map((payment) => (
            <article key={payment.id} className="rounded-3xl bg-white p-5 ring-1 ring-forest-950/[0.07]">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={payment.status === 'recorded' ? 'sage' : 'gold'}>
                      {payment.status_label}
                    </Badge>
                    <span className="font-mono text-[0.7rem] text-muted">{payment.reference}</span>
                    {payment.method === 'pesacore' && <Badge tone="muted">M-Pesa</Badge>}
                  </div>
                  <h3 className="mt-2 font-display text-lg text-forest-950">
                    {formatKes(payment.amount_kes)} · {payment.method_label}
                  </h3>
                  <p className="text-[0.82rem] text-muted">
                    {payment.appointment_reference} · {payment.recipient_name} · {payment.service_name}
                  </p>
                  <p className="mt-1 text-[0.78rem] text-muted">
                    Received {formatDate(payment.received_on)}
                    {payment.receipt_number ? ` · receipt ${payment.receipt_number}` : ''}
                    {payment.recorded_by_name ? ` · entered by ${payment.recorded_by_name}` : ''}
                  </p>
                  {Number(payment.refunded_amount_kes) > 0 && (
                    <p className="mt-1 text-[0.78rem] text-forest-800">
                      Refunded {formatKes(payment.refunded_amount_kes)}
                      {payment.refund_reason ? ` · ${payment.refund_reason}` : ''}
                    </p>
                  )}
                </div>
                {payment.status !== 'refunded' && payment.method !== 'pesacore' && (
                  <div className="w-full max-w-xs space-y-2">
                    <input
                      className="field-input py-2 text-[0.82rem]"
                      placeholder="Refund amount"
                      aria-label={`Refund amount for ${payment.reference}`}
                      inputMode="decimal"
                      value={refund.id === payment.id ? refund.amount : ''}
                      onChange={(event) =>
                        setRefund({ id: payment.id, amount: event.target.value, reason: refund.reason })
                      }
                    />
                    <input
                      className="field-input py-2 text-[0.82rem]"
                      placeholder="Refund reason"
                      aria-label={`Refund reason for ${payment.reference}`}
                      value={refund.id === payment.id ? refund.reason : ''}
                      onChange={(event) =>
                        setRefund({ id: payment.id, amount: refund.amount, reason: event.target.value })
                      }
                    />
                    <Button
                      variant="danger"
                      size="sm"
                      loading={busy === payment.id}
                      onClick={() => void submitRefund(payment)}
                    >
                      Refund
                    </Button>
                  </div>
                )}
                {payment.method === 'pesacore' && payment.status !== 'refunded' && (
                  <p className="max-w-[13rem] text-[0.74rem] text-muted">
                    Refund this one from the Card and mobile money list above.
                  </p>
                )}
              </div>
            </article>
          ))}
        </div>

        {payments && (
          <LoadMore
            shown={payments.length}
            total={paymentTotal}
            loading={loadingMorePayments}
            onClick={() => {
              setLoadingMorePayments(true)
              void loadPayments(paymentPage + 1).finally(() => setLoadingMorePayments(false))
            }}
          />
        )}
      </section>
    </div>
  )
}
