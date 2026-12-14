import { useEffect, useState } from 'react'
import { useAuth } from '../../context/AuthContext'
import { Alert, Badge, Button, EmptyState, Spinner } from '../../components/ui'
import { Calendar, Phone } from '../../components/icons'
import {
  api,
  ApiError,
  type AdminCustomer,
  type AdminPayment,
  type OperationsAppointment,
} from '../../lib/api'
import { formatDate, formatDateTime, formatKes } from '../../lib/format'
import LoadMore from '../../components/LoadMore'

type Detail = AdminCustomer & { appointments: OperationsAppointment[]; payments: AdminPayment[] }

export default function Customers() {
  const { user } = useAuth()
  const [customers, setCustomers] = useState<AdminCustomer[] | null>(null)
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [loadingMore, setLoadingMore] = useState(false)
  const [search, setSearch] = useState('')
  const [state, setState] = useState<'all' | 'active' | 'suspended'>('all')
  const [detail, setDetail] = useState<Detail | null>(null)
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState('')
  const [reason, setReason] = useState('')

  function load(nextPage = 1) {
    const params: { search?: string; state?: string; page: number; page_size: number } = {
      page: nextPage,
      page_size: 25,
    }
    if (search.trim()) params.search = search.trim()
    if (state !== 'all') params.state = state
    return api
      .adminCustomers(params)
      .then((result) => {
        setCustomers((current) =>
          nextPage === 1 || !current ? result.results : [...current, ...result.results],
        )
        setTotal(result.count)
        setPage(result.page)
      })
      .catch(() => setError('We could not load customers. Refresh the page to try again.'))
  }

  useEffect(() => {
    if (user?.role !== 'admin') return
    void load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.role, state])

  if (!user) return null
  if (user.role !== 'admin') {
    return (
      <div className="space-y-6">
        <h1 className="font-display text-[2rem] text-forest-950">Customers</h1>
        <Alert variant="info">Only administrators can manage customer accounts.</Alert>
      </div>
    )
  }

  async function open(customer: AdminCustomer) {
    setBusy(customer.id)
    setActionError('')
    setReason('')
    try {
      setDetail(await api.adminCustomer(customer.id))
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught.message : 'Could not open this customer.')
    } finally {
      setBusy('')
    }
  }

  async function toggle(customer: AdminCustomer) {
    setBusy(customer.id)
    setActionError('')
    try {
      if (customer.is_active) {
        if (reason.trim().length < 5) {
          setActionError('Write a short reason before suspending an account.')
          return
        }
        await api.suspendAccount(customer.id, 'customers', reason.trim())
        setNotice(`${customer.full_name}'s account is suspended and signed out.`)
      } else {
        await api.restoreAccount(customer.id, 'customers')
        setNotice(`${customer.full_name}'s account is active again.`)
      }
      await load()
      setDetail(null)
      setReason('')
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught.message : 'Could not change this account.')
    } finally {
      setBusy('')
    }
  }

  return (
    <div className="space-y-6">
      <header>
        <p className="eyebrow">Operations</p>
        <h1 className="mt-2 font-display text-[2.1rem] leading-[1.08] tracking-[-0.02em] text-forest-950 sm:text-[2.5rem]">
          Customers
        </h1>
        <p className="mt-2 max-w-2xl text-[0.92rem] leading-relaxed text-muted">
          Find an account, review its visits and payments, or suspend access. Suspension ends every
          active session immediately.
        </p>
      </header>

      {error && <Alert variant="error">{error}</Alert>}
      {actionError && <Alert variant="error">{actionError}</Alert>}
      {notice && <Alert variant="success">{notice}</Alert>}

      <div className="flex flex-col gap-3 sm:flex-row">
        <form
          className="flex flex-1 gap-2"
          onSubmit={(event) => {
            event.preventDefault()
            void load()
          }}
        >
          <input
            className="field-input py-2.5 text-[0.86rem]"
            placeholder="Search name, email or phone"
            aria-label="Search customers"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
          <Button type="submit" variant="secondary" size="sm">
            Search
          </Button>
        </form>
        <div className="flex gap-2">
          {(['all', 'active', 'suspended'] as const).map((value) => (
            <button
              key={value}
              type="button"
              onClick={() => setState(value)}
              className={`rounded-full px-3.5 py-2 text-[0.78rem] font-medium capitalize transition ${
                state === value
                  ? 'bg-forest-900 text-bone'
                  : 'bg-white text-forest-950/65 ring-1 ring-inset ring-forest-900/10'
              }`}
            >
              {value}
            </button>
          ))}
        </div>
      </div>

      {!customers && !error && (
        <div className="flex items-center gap-3 py-10 text-sm text-muted">
          <Spinner className="h-5 w-5" /> Loading customers…
        </div>
      )}

      {customers && customers.length === 0 && (
        <EmptyState
          title="No customers in this view"
          description="Try another search term or show all accounts."
        />
      )}

      <div className="space-y-3">
        {(customers || []).map((customer) => (
          <article key={customer.id} className="rounded-3xl bg-white p-5 ring-1 ring-forest-950/[0.07]">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={customer.is_active ? 'sage' : 'gold'}>
                    {customer.is_active ? 'Active' : 'Suspended'}
                  </Badge>
                  {!customer.mfa_enabled && <Badge tone="muted">No second factor</Badge>}
                </div>
                <h2 className="mt-2 font-display text-lg text-forest-950">{customer.full_name}</h2>
                <p className="text-[0.82rem] text-muted">{customer.email}</p>
                <p className="mt-1 flex items-center gap-1.5 text-[0.78rem] text-muted">
                  <Phone className="h-3.5 w-3.5" /> {customer.phone || 'No phone on file'}
                </p>
              </div>
              <div className="grid grid-cols-3 gap-4 text-center">
                <div>
                  <p className="font-display text-lg text-forest-950">{customer.appointment_count}</p>
                  <p className="text-[0.68rem] uppercase tracking-[0.1em] text-muted">Visits</p>
                </div>
                <div>
                  <p className="font-display text-lg text-forest-950">{customer.completed_count}</p>
                  <p className="text-[0.68rem] uppercase tracking-[0.1em] text-muted">Done</p>
                </div>
                <div>
                  <p className="font-display text-lg text-forest-950">{formatKes(customer.total_spent_kes)}</p>
                  <p className="text-[0.68rem] uppercase tracking-[0.1em] text-muted">Paid</p>
                </div>
              </div>
            </div>

            <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-forest-900/[0.07] pt-3">
              <Button variant="secondary" size="sm" onClick={() => void open(customer)}>
                {detail?.id === customer.id ? 'Refresh record' : 'Open record'}
              </Button>
              {customer.is_active ? (
                <input
                  className="field-input max-w-xs py-2 text-[0.82rem]"
                  placeholder="Reason for suspension"
                  aria-label={`Suspension reason for ${customer.full_name}`}
                  value={detail?.id === customer.id ? reason : ''}
                  onChange={(event) => {
                    setDetail(null)
                    setReason(event.target.value)
                  }}
                />
              ) : null}
              <Button
                variant={customer.is_active ? 'danger' : 'primary'}
                size="sm"
                loading={busy === customer.id}
                onClick={() => void toggle(customer)}
              >
                {customer.is_active ? 'Suspend account' : 'Restore account'}
              </Button>
              <span className="text-[0.74rem] text-muted">
                Joined {formatDateTime(customer.date_joined)}
                {customer.last_appointment_on
                  ? ` · last visit ${formatDate(customer.last_appointment_on)}`
                  : ''}
              </span>
            </div>

            {detail?.id === customer.id && (
              <div className="mt-4 grid gap-4 lg:grid-cols-2">
                <div>
                  <p className="text-[0.7rem] font-semibold uppercase tracking-[0.14em] text-muted">
                    Recent visits
                  </p>
                  {detail.appointments.length === 0 ? (
                    <p className="mt-1 text-[0.84rem] text-muted">No visits requested.</p>
                  ) : (
                    <ul className="mt-2 space-y-2 text-[0.84rem] text-forest-900">
                      {detail.appointments.map((item) => (
                        <li key={item.reference} className="rounded-xl bg-sage-50/80 px-3 py-2">
                          <span className="flex items-center gap-2">
                            <Calendar className="h-3.5 w-3.5 text-forest-600" />
                            {formatDate(item.scheduled_date)} · {item.service_name}
                          </span>
                          <span className="mt-1 block text-[0.76rem] text-muted">
                            {item.status_label}
                            {item.assigned_nurse_name ? ` · ${item.assigned_nurse_name}` : ''} ·{' '}
                            {formatKes(item.total_kes)}
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
                <div>
                  <p className="text-[0.7rem] font-semibold uppercase tracking-[0.14em] text-muted">
                    Payments
                  </p>
                  {detail.payments.length === 0 ? (
                    <p className="mt-1 text-[0.84rem] text-muted">No payment recorded.</p>
                  ) : (
                    <ul className="mt-2 space-y-2 text-[0.84rem] text-forest-900">
                      {detail.payments.map((payment) => (
                        <li key={payment.id} className="rounded-xl bg-sage-50/80 px-3 py-2">
                          {formatKes(payment.amount_kes)} · {payment.method_label}
                          <span className="mt-1 block text-[0.76rem] text-muted">
                            {payment.status_label} · {payment.appointment_reference}
                          </span>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </div>
            )}
          </article>
        ))}
      </div>

      {customers && (
        <LoadMore
          shown={customers.length}
          total={total}
          loading={loadingMore}
          onClick={() => {
            setLoadingMore(true)
            void load(page + 1).finally(() => setLoadingMore(false))
          }}
        />
      )}
    </div>
  )
}
