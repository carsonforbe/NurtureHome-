import { useEffect, useState } from 'react'
import { useAuth } from '../../context/AuthContext'
import { Alert, Badge, Button, EmptyState, Spinner } from '../../components/ui'
import { Calendar, Clock, MapPin, Phone } from '../../components/icons'
import { api, ApiError, type OperationsAppointment } from '../../lib/api'
import LoadMore from '../../components/LoadMore'
import { formatDate, formatKes } from '../../lib/format'

const statusOptions = [
  ['active', 'Active'],
  ['requested', 'Requested'],
  ['confirmed', 'Confirmed'],
  ['completed', 'Completed'],
  ['missed', 'Missed'],
  ['cancelled_by_patient', 'Cancelled'],
] as const

const windows = [
  ['morning', 'Morning · 08:00–11:00'],
  ['afternoon', 'Afternoon · 13:00–16:00'],
  ['evening', 'Evening · 16:00–18:00'],
] as const

export default function Bookings() {
  const { user } = useAuth()
  const [bookings, setBookings] = useState<OperationsAppointment[] | null>(null)
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [loadingMore, setLoadingMore] = useState(false)
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState('')
  const [status, setStatus] = useState<string>('active')
  const [search, setSearch] = useState('')
  const [open, setOpen] = useState('')
  const [reason, setReason] = useState('')
  const [moveDate, setMoveDate] = useState('')
  const [moveWindow, setMoveWindow] = useState('morning')

  function load(value = status, nextPage = 1) {
    const params: { status?: string; search?: string; page: number; page_size: number } = {
      page: nextPage,
      page_size: 20,
    }
    if (value !== 'all') params.status = value
    if (search.trim()) params.search = search.trim()
    return api
      .operationsAppointments(params)
      .then((result) => {
        setBookings((current) =>
          nextPage === 1 || !current ? result.results : [...current, ...result.results],
        )
        setTotal(result.count)
        setPage(result.page)
      })
      .catch(() => setError('We could not load bookings. Refresh the page to try again.'))
  }

  useEffect(() => {
    if (user?.role !== 'admin') return
    void load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.role, status])

  if (!user) return null
  if (user.role !== 'admin') {
    return (
      <div className="space-y-6">
        <h1 className="font-display text-[2rem] text-forest-950">Bookings</h1>
        <Alert variant="info">Only administrators can oversee bookings.</Alert>
      </div>
    )
  }

  function replace(updated: OperationsAppointment) {
    setBookings((current) =>
      (current || []).map((item) => (item.reference === updated.reference ? updated : item)),
    )
  }

  async function submitCancel(reference: string) {
    if (reason.trim().length < 5) {
      setActionError('Write a short reason for the cancellation.')
      return
    }
    setBusy(reference)
    setActionError('')
    try {
      const updated = await api.cancelAppointmentAsBusiness(reference, reason.trim())
      replace(updated)
      setNotice(`${reference} was cancelled. The family can see the reason.`)
      setOpen('')
      setReason('')
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught.message : 'Could not cancel the visit.')
    } finally {
      setBusy('')
    }
  }

  async function submitReschedule(reference: string) {
    if (!moveDate) {
      setActionError('Choose a new date.')
      return
    }
    setBusy(reference)
    setActionError('')
    try {
      const updated = await api.rescheduleAppointment(reference, moveDate, moveWindow)
      replace(updated)
      setNotice(`${reference} moved to ${formatDate(updated.scheduled_date)}.`)
      setOpen('')
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught.message : 'Could not move this visit.')
    } finally {
      setBusy('')
    }
  }

  return (
    <div className="space-y-6">
      <header>
        <p className="eyebrow">Operations</p>
        <h1 className="mt-2 font-display text-[2.1rem] leading-[1.08] tracking-[-0.02em] text-forest-950 sm:text-[2.5rem]">
          All bookings
        </h1>
        <p className="mt-2 max-w-2xl text-[0.92rem] leading-relaxed text-muted">
          Review every request, cancel a visit with a recorded reason, or move it to another
          available day. Each change is audited.
        </p>
      </header>

      {error && <Alert variant="error">{error}</Alert>}
      {actionError && <Alert variant="error">{actionError}</Alert>}
      {notice && <Alert variant="success">{notice}</Alert>}

      <div className="flex flex-col gap-3 sm:flex-row sm:items-center">
        <form
          className="flex flex-1 gap-2"
          onSubmit={(event) => {
            event.preventDefault()
            void load()
          }}
        >
          <input
            className="field-input py-2.5 text-[0.86rem]"
            placeholder="Search reference, patient, phone or service"
            aria-label="Search bookings"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
          <Button type="submit" variant="secondary" size="sm">
            Search
          </Button>
        </form>
        <div className="no-scrollbar flex gap-2 overflow-x-auto">
          {statusOptions.map(([value, label]) => (
            <button
              key={value}
              type="button"
              onClick={() => setStatus(value)}
              className={`whitespace-nowrap rounded-full px-3.5 py-2 text-[0.78rem] font-medium transition ${
                status === value
                  ? 'bg-forest-900 text-bone'
                  : 'bg-white text-forest-950/65 ring-1 ring-inset ring-forest-900/10'
              }`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {!bookings && !error && (
        <div className="flex items-center gap-3 py-10 text-sm text-muted">
          <Spinner className="h-5 w-5" /> Loading bookings…
        </div>
      )}

      {bookings && bookings.length === 0 && (
        <EmptyState
          title="No bookings in this view"
          description="Change the status filter or search for a different reference."
        />
      )}

      <div className="space-y-3">
        {(bookings || []).map((booking) => {
          const active = ['requested', 'confirmed'].includes(booking.status)
          return (
            <article key={booking.reference} className="rounded-3xl bg-white p-5 ring-1 ring-forest-950/[0.07]">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <Badge tone={booking.status === 'completed' ? 'emerald' : booking.status === 'requested' ? 'gold' : 'sage'}>
                      {booking.status_label}
                    </Badge>
                    <span className="font-mono text-[0.7rem] text-muted">{booking.reference}</span>
                    {!booking.assigned_nurse_name && active && <Badge tone="muted">Unassigned</Badge>}
                  </div>
                  <h2 className="mt-2 font-display text-lg text-forest-950">{booking.recipient_name}</h2>
                  <p className="text-[0.82rem] text-muted">
                    {booking.service_name} · {formatKes(booking.total_kes)} · requested by {booking.owner_name}
                  </p>
                </div>
                <div className="text-right text-[0.82rem] text-forest-900">
                  {booking.assigned_nurse_name ? (
                    <p className="font-medium">{booking.assigned_nurse_name}</p>
                  ) : (
                    <p className="text-muted">No nurse yet</p>
                  )}
                  {booking.visit_status_label && (
                    <p className="text-[0.76rem] text-muted">{booking.visit_status_label}</p>
                  )}
                </div>
              </div>

              <div className="mt-3 grid gap-2 rounded-2xl bg-sage-50/80 p-4 text-[0.82rem] text-forest-900/85 sm:grid-cols-2">
                <p className="flex items-start gap-2">
                  <Calendar className="mt-0.5 h-4 w-4 shrink-0 text-forest-600" />
                  {formatDate(booking.scheduled_date)}
                </p>
                <p className="flex items-start gap-2">
                  <Clock className="mt-0.5 h-4 w-4 shrink-0 text-forest-600" />
                  {booking.time_window_label}
                </p>
                <p className="flex items-start gap-2">
                  <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-forest-600" />
                  {booking.address_line1} · {booking.area_name}
                </p>
                <p className="flex items-start gap-2">
                  <Phone className="mt-0.5 h-4 w-4 shrink-0 text-forest-600" />
                  {booking.contact_phone}
                </p>
              </div>

              {active && (
                <div className="mt-3">
                  <Button
                    variant="secondary"
                    size="sm"
                    onClick={() => {
                      setOpen(open === booking.reference ? '' : booking.reference)
                      setReason('')
                      setMoveDate('')
                      setMoveWindow(booking.time_window)
                      setActionError('')
                    }}
                  >
                    {open === booking.reference ? 'Close actions' : 'Change this booking'}
                  </Button>

                  {open === booking.reference && (
                    <div className="mt-3 grid gap-4 rounded-2xl border border-forest-900/10 p-4 lg:grid-cols-2">
                      <div className="space-y-2">
                        <p className="text-[0.7rem] font-semibold uppercase tracking-[0.14em] text-muted">
                          Move the visit
                        </p>
                        <input
                          type="date"
                          className="field-input py-2 text-[0.84rem]"
                          aria-label="New date"
                          value={moveDate}
                          onChange={(event) => setMoveDate(event.target.value)}
                        />
                        <select
                          className="field-input py-2 text-[0.84rem]"
                          aria-label="New time window"
                          value={moveWindow}
                          onChange={(event) => setMoveWindow(event.target.value)}
                        >
                          {windows.map(([value, label]) => (
                            <option key={value} value={value}>
                              {label}
                            </option>
                          ))}
                        </select>
                        <Button
                          size="sm"
                          loading={busy === booking.reference}
                          onClick={() => void submitReschedule(booking.reference)}
                        >
                          Save new time
                        </Button>
                      </div>
                      <div className="space-y-2">
                        <p className="text-[0.7rem] font-semibold uppercase tracking-[0.14em] text-muted">
                          Cancel with a reason
                        </p>
                        <textarea
                          className="field-input min-h-[4.4rem] py-2 text-[0.84rem]"
                          maxLength={300}
                          placeholder="Why is this visit cancelled?"
                          aria-label="Cancellation reason"
                          value={reason}
                          onChange={(event) => setReason(event.target.value)}
                        />
                        <Button
                          variant="danger"
                          size="sm"
                          loading={busy === booking.reference}
                          onClick={() => void submitCancel(booking.reference)}
                        >
                          Cancel this visit
                        </Button>
                      </div>
                    </div>
                  )}
                </div>
              )}
            </article>
          )
        })}
      </div>

      {bookings && (
        <LoadMore
          shown={bookings.length}
          total={total}
          loading={loadingMore}
          onClick={() => {
            setLoadingMore(true)
            void load(status, page + 1).finally(() => setLoadingMore(false))
          }}
        />
      )}
    </div>
  )
}
