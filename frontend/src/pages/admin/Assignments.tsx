import { useEffect, useMemo, useState } from 'react'
import { useAuth } from '../../context/AuthContext'
import { Alert, Badge, Button, EmptyState, Spinner } from '../../components/ui'
import { Calendar, Clock, MapPin, Shield, UserIcon } from '../../components/icons'
import {
  api,
  ApiError,
  type OperationsAppointment,
  type OperationsNurse,
} from '../../lib/api'
import { formatDate } from '../../lib/format'
import LoadMore from '../../components/LoadMore'

type Tab = 'requested' | 'confirmed' | 'all'

function statusTone(status: string): 'sage' | 'gold' | 'emerald' | 'muted' {
  if (status === 'confirmed') return 'emerald'
  if (status === 'requested') return 'gold'
  return 'muted'
}

export default function Assignments() {
  const { user } = useAuth()
  const [appointments, setAppointments] = useState<OperationsAppointment[] | null>(null)
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [loadingMore, setLoadingMore] = useState(false)
  const [nurses, setNurses] = useState<OperationsNurse[]>([])
  const [tab, setTab] = useState<Tab>('requested')
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [busy, setBusy] = useState('')
  const [choices, setChoices] = useState<Record<string, string>>({})

  function loadAppointments(nextPage = 1) {
    return api
      .operationsAppointments({ status: 'active', page: nextPage, page_size: 20 })
      .then((result) => {
        setAppointments((current) =>
          nextPage === 1 || !current ? result.results : [...current, ...result.results],
        )
        setTotal(result.count)
        setPage(result.page)
        setChoices((current) => ({
          ...Object.fromEntries(
            result.results.map((appointment) => [
              appointment.reference,
              appointment.assigned_nurse_id || '',
            ]),
          ),
          ...current,
        }))
      })
      .catch(() => setError('We could not load operations. Refresh the page to try again.'))
  }

  useEffect(() => {
    if (user?.role !== 'admin') return
    void loadAppointments()
    api
      .operationsNurses()
      .then(setNurses)
      .catch(() => setError('We could not load operations. Refresh the page to try again.'))
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.role])

  const assignable = useMemo(() => nurses.filter((nurse) => nurse.is_assignable), [nurses])
  const filtered = useMemo(() => {
    const list = appointments || []
    return list.filter((appointment) => {
      if (tab === 'all') return ['requested', 'confirmed'].includes(appointment.status)
      return appointment.status === tab
    })
  }, [appointments, tab])

  if (!user) return null
  if (user.role !== 'admin') {
    return (
      <div className="space-y-6">
        <h1 className="font-display text-[2rem] text-forest-950">Assignments</h1>
        <Alert variant="info">Only administrators can assign visits.</Alert>
      </div>
    )
  }

  async function assign(reference: string) {
    const nurseId = choices[reference] || assignable[0]?.user_id
    if (!nurseId) {
      setActionError('No verified nurse is available. Verify a nurse profile and licence first.')
      return
    }
    setBusy(reference)
    setActionError('')
    try {
      const updated = await api.assignAppointment(reference, nurseId)
      setAppointments((current) =>
        (current || []).map((item) => (item.reference === reference ? updated : item)),
      )
      setChoices((current) => ({ ...current, [reference]: nurseId }))
    } catch (caught) {
      setActionError(
        caught instanceof ApiError ? caught.message : 'Could not assign this visit. Try again.',
      )
    } finally {
      setBusy('')
    }
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">Operations</p>
          <h1 className="mt-2 font-display text-[2.1rem] leading-[1.08] tracking-[-0.02em] text-forest-950 sm:text-[2.5rem]">
            Assign visits
          </h1>
          <p className="mt-2 max-w-xl text-[0.92rem] leading-relaxed text-muted">
            Match requested visits to verified nurses. Availability, time off and double bookings
            are checked by the server.
          </p>
        </div>
        <div className="rounded-2xl bg-white px-4 py-3 text-[0.8rem] text-forest-900 ring-1 ring-forest-950/[0.07]">
          <p className="flex items-center gap-2">
            <Shield className="h-4 w-4 text-forest-600" /> {assignable.length} assignable nurse
            {assignable.length === 1 ? '' : 's'}
          </p>
        </div>
      </header>

      {error && <Alert variant="error">{error}</Alert>}
      {actionError && <Alert variant="error">{actionError}</Alert>}

      {nurses.length > 0 && assignable.length === 0 && (
        <Alert variant="warning">
          No nurse is ready for assignments. Check verification, licence expiry, second factor and
          availability in the professional profile.
        </Alert>
      )}

      <div className="flex flex-wrap gap-2">
        {(
          [
            ['requested', 'To assign'],
            ['confirmed', 'Confirmed'],
            ['all', 'Active'],
          ] as [Tab, string][]
        ).map(([value, label]) => (
          <button
            key={value}
            type="button"
            onClick={() => setTab(value)}
            className={`rounded-full px-4 py-2 text-[0.8rem] font-medium transition ${
              tab === value
                ? 'bg-forest-900 text-bone'
                : 'bg-white text-forest-950/65 ring-1 ring-inset ring-forest-900/10'
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {!appointments && !error && (
        <div className="flex items-center gap-3 py-10 text-sm text-muted">
          <Spinner className="h-5 w-5" /> Loading requested visits…
        </div>
      )}

      {appointments && filtered.length === 0 && (
        <EmptyState
          title={tab === 'requested' ? 'No visits waiting for assignment' : 'No visits in this view'}
          description="New patient requests will appear here. Confirmed visits show the assigned nurse."
        />
      )}

      <div className="space-y-3">
        {filtered.map((appointment) => (
          <article
            key={appointment.reference}
            className="rounded-3xl bg-white p-5 ring-1 ring-forest-950/[0.07] sm:p-6"
          >
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={statusTone(appointment.status)}>{appointment.status_label}</Badge>
                  <span className="font-mono text-[0.7rem] text-muted">{appointment.reference}</span>
                </div>
                <h2 className="mt-2 font-display text-xl text-forest-950">
                  {appointment.recipient_name}
                </h2>
                <p className="text-[0.82rem] text-muted">
                  {appointment.service_name} · requested by {appointment.owner_name}
                </p>
              </div>
              <div className="text-right">
                {appointment.assigned_nurse_name ? (
                  <>
                    <p className="text-[0.7rem] uppercase tracking-[0.12em] text-muted">Nurse</p>
                    <p className="text-[0.85rem] font-medium text-forest-950">
                      {appointment.assigned_nurse_name}
                    </p>
                  </>
                ) : (
                  <Badge tone="gold">Unassigned</Badge>
                )}
              </div>
            </div>

            <div className="mt-4 grid gap-2 rounded-2xl bg-sage-50/80 p-4 text-[0.82rem] text-forest-900/85 sm:grid-cols-2">
              <p className="flex items-start gap-2">
                <Calendar className="mt-0.5 h-4 w-4 shrink-0 text-forest-600" />
                {formatDate(appointment.scheduled_date)}
              </p>
              <p className="flex items-start gap-2">
                <Clock className="mt-0.5 h-4 w-4 shrink-0 text-forest-600" />
                {appointment.time_window_label}
              </p>
              <p className="flex items-start gap-2 sm:col-span-2">
                <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-forest-600" />
                {appointment.address_line1} · {appointment.area_name}
              </p>
            </div>

            {['requested', 'confirmed'].includes(appointment.status) && (
              <div className="mt-4 flex flex-col gap-3 border-t border-forest-900/[0.07] pt-4 sm:flex-row sm:items-end">
                <div className="min-w-0 flex-1">
                  <label htmlFor={`nurse-${appointment.reference}`} className="field-label">
                    {appointment.assigned_nurse_name ? 'Reassign to' : 'Choose a nurse'}
                  </label>
                  <select
                    id={`nurse-${appointment.reference}`}
                    className="field-input py-2.5 text-[0.86rem]"
                    value={choices[appointment.reference] || ''}
                    onChange={(event) =>
                      setChoices((current) => ({
                        ...current,
                        [appointment.reference]: event.target.value,
                      }))
                    }
                  >
                    <option value="">Select a verified nurse</option>
                    {assignable.map((nurse) => (
                      <option key={nurse.id} value={nurse.user_id}>
                        {nurse.full_name}
                        {nurse.specialities ? ` · ${nurse.specialities}` : ''}
                      </option>
                    ))}
                  </select>
                </div>
                <Button
                  type="button"
                  loading={busy === appointment.reference}
                  onClick={() => void assign(appointment.reference)}
                  disabled={assignable.length === 0}
                >
                  {appointment.assigned_nurse_name ? 'Reassign visit' : 'Assign visit'}
                </Button>
              </div>
            )}

            {appointment.visit_status && (
              <p className="mt-3 flex items-center gap-2 text-[0.76rem] text-muted">
                <UserIcon className="h-3.5 w-3.5" /> Visit record status: {appointment.visit_status}
              </p>
            )}
          </article>
        ))}
      </div>

      {appointments && (
        <LoadMore
          shown={appointments.length}
          total={total}
          loading={loadingMore}
          onClick={() => {
            setLoadingMore(true)
            void loadAppointments(page + 1).finally(() => setLoadingMore(false))
          }}
        />
      )}
    </div>
  )
}
