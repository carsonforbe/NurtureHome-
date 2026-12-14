import { useEffect, useState } from 'react'
import { useAuth } from '../../context/AuthContext'
import { Alert, Badge, Button, EmptyState, Spinner } from '../../components/ui'
import { api, ApiError, type AdminComplaint } from '../../lib/api'
import { formatDateTime } from '../../lib/format'
import LoadMore from '../../components/LoadMore'

const categories = [
  ['clinical', 'Clinical care'],
  ['scheduling', 'Scheduling or lateness'],
  ['billing', 'Billing or payment'],
  ['conduct', 'Staff conduct'],
  ['other', 'Other'],
] as const

const nextStatuses: Record<string, [string, string][]> = {
  new: [
    ['in_review', 'Start review'],
    ['dismissed', 'Dismiss'],
  ],
  in_review: [
    ['resolved', 'Mark resolved'],
    ['dismissed', 'Dismiss'],
  ],
  resolved: [],
  dismissed: [['in_review', 'Reopen']],
}

const emptyForm = {
  raised_by_name: '',
  raised_by_email: '',
  raised_by_phone: '',
  category: 'scheduling',
  subject: '',
  details: '',
  appointment_reference: '',
}

export default function Complaints() {
  const { user } = useAuth()
  const [complaints, setComplaints] = useState<AdminComplaint[] | null>(null)
  const [total, setTotal] = useState(0)
  const [page, setPage] = useState(1)
  const [loadingMore, setLoadingMore] = useState(false)
  const [filter, setFilter] = useState<'open' | 'all'>('open')
  const [form, setForm] = useState(emptyForm)
  const [showForm, setShowForm] = useState(false)
  const [notes, setNotes] = useState<Record<string, string>>({})
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState('')

  function load(nextPage = 1) {
    return api
      .adminComplaints(filter === 'open' ? 'open' : undefined, nextPage, 25)
      .then((result) => {
        setComplaints((current) =>
          nextPage === 1 || !current ? result.results : [...current, ...result.results],
        )
        setTotal(result.count)
        setPage(result.page)
      })
      .catch(() => setError('We could not load complaints. Refresh the page to try again.'))
  }

  useEffect(() => {
    if (user?.role !== 'admin') return
    void load()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.role, filter])

  if (!user) return null
  if (user.role !== 'admin') {
    return (
      <div className="space-y-6">
        <h1 className="font-display text-[2rem] text-forest-950">Complaints</h1>
        <Alert variant="info">Only administrators can handle complaints.</Alert>
      </div>
    )
  }

  async function create(event: React.FormEvent) {
    event.preventDefault()
    setBusy('create')
    setActionError('')
    try {
      const created = await api.createComplaint({
        ...form,
        raised_by_email: form.raised_by_email.trim(),
        raised_by_phone: form.raised_by_phone.trim(),
        appointment_reference: form.appointment_reference.trim(),
      })
      setComplaints((current) => [created, ...(current || [])])
      setTotal((current) => current + 1)
      setNotice(`${created.reference} logged for ${created.raised_by_name}.`)
      setForm(emptyForm)
      setShowForm(false)
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught.message : 'Could not log this complaint.')
    } finally {
      setBusy('')
    }
  }

  async function move(complaint: AdminComplaint, status: string) {
    setBusy(complaint.id)
    setActionError('')
    try {
      const updated = await api.updateComplaint(complaint.id, status, notes[complaint.id] || '')
      setComplaints((current) =>
        (current || []).map((item) => (item.id === updated.id ? updated : item)),
      )
      setNotice(`${updated.reference} is now ${updated.status_label.toLowerCase()}.`)
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught.message : 'Could not update this complaint.')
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
            Complaints
          </h1>
          <p className="mt-2 max-w-2xl text-[0.92rem] leading-relaxed text-muted">
            Log a concern raised by phone or email, then record how it was handled. A closing note
            is required before a complaint can be resolved or dismissed.
          </p>
        </div>
        <Button variant="secondary" size="sm" onClick={() => setShowForm(!showForm)}>
          {showForm ? 'Close form' : 'Log a complaint'}
        </Button>
      </header>

      {error && <Alert variant="error">{error}</Alert>}
      {actionError && <Alert variant="error">{actionError}</Alert>}
      {notice && <Alert variant="success">{notice}</Alert>}

      {showForm && (
        <form
          className="grid gap-3 rounded-3xl bg-white p-5 ring-1 ring-forest-950/[0.07] sm:grid-cols-2"
          onSubmit={create}
        >
          <input
            className="field-input py-2.5 text-[0.86rem]"
            placeholder="Name of the person raising it"
            aria-label="Name"
            required
            value={form.raised_by_name}
            onChange={(event) => setForm({ ...form, raised_by_name: event.target.value })}
          />
          <input
            className="field-input py-2.5 text-[0.86rem]"
            placeholder="Email (optional)"
            aria-label="Email"
            type="email"
            value={form.raised_by_email}
            onChange={(event) => setForm({ ...form, raised_by_email: event.target.value })}
          />
          <input
            className="field-input py-2.5 text-[0.86rem]"
            placeholder="Phone (optional)"
            aria-label="Phone"
            value={form.raised_by_phone}
            onChange={(event) => setForm({ ...form, raised_by_phone: event.target.value })}
          />
          <select
            className="field-input py-2.5 text-[0.86rem]"
            aria-label="Category"
            value={form.category}
            onChange={(event) => setForm({ ...form, category: event.target.value })}
          >
            {categories.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
          <input
            className="field-input py-2.5 text-[0.86rem] sm:col-span-2"
            placeholder="Subject"
            aria-label="Subject"
            required
            value={form.subject}
            onChange={(event) => setForm({ ...form, subject: event.target.value })}
          />
          <input
            className="field-input py-2.5 text-[0.86rem]"
            placeholder="Appointment reference (optional)"
            aria-label="Appointment reference"
            value={form.appointment_reference}
            onChange={(event) => setForm({ ...form, appointment_reference: event.target.value })}
          />
          <textarea
            className="field-input min-h-[5rem] py-2.5 text-[0.86rem] sm:col-span-2"
            placeholder="What happened?"
            aria-label="Details"
            required
            minLength={10}
            value={form.details}
            onChange={(event) => setForm({ ...form, details: event.target.value })}
          />
          <div className="sm:col-span-2">
            <Button type="submit" size="sm" loading={busy === 'create'}>
              Save complaint
            </Button>
          </div>
        </form>
      )}

      <div className="flex gap-2">
        {(['open', 'all'] as const).map((value) => (
          <button
            key={value}
            type="button"
            onClick={() => setFilter(value)}
            className={`rounded-full px-4 py-2 text-[0.8rem] font-medium capitalize transition ${
              filter === value
                ? 'bg-forest-900 text-bone'
                : 'bg-white text-forest-950/65 ring-1 ring-inset ring-forest-900/10'
            }`}
          >
            {value}
          </button>
        ))}
      </div>

      {!complaints && !error && (
        <div className="flex items-center gap-3 py-10 text-sm text-muted">
          <Spinner className="h-5 w-5" /> Loading complaints…
        </div>
      )}

      {complaints && complaints.length === 0 && (
        <EmptyState
          title={filter === 'open' ? 'No open complaints' : 'No complaints yet'}
          description="Logged concerns appear here with their reference and history."
        />
      )}

      <div className="space-y-3">
        {(complaints || []).map((complaint) => (
          <article key={complaint.id} className="rounded-3xl bg-white p-5 ring-1 ring-forest-950/[0.07]">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={complaint.status === 'resolved' ? 'emerald' : complaint.status === 'new' ? 'gold' : 'sage'}>
                    {complaint.status_label}
                  </Badge>
                  <Badge tone="muted">{complaint.category_label}</Badge>
                  <span className="font-mono text-[0.7rem] text-muted">{complaint.reference}</span>
                </div>
                <h2 className="mt-2 font-display text-lg text-forest-950">{complaint.subject}</h2>
                <p className="text-[0.82rem] text-muted">
                  {complaint.raised_by_name}
                  {complaint.raised_by_phone ? ` · ${complaint.raised_by_phone}` : ''}
                  {complaint.raised_by_email ? ` · ${complaint.raised_by_email}` : ''}
                </p>
                <p className="mt-2 max-w-2xl text-[0.86rem] leading-relaxed text-forest-900/85">
                  {complaint.details}
                </p>
                <p className="mt-1 text-[0.76rem] text-muted">
                  Logged {formatDateTime(complaint.created_at)}
                  {complaint.appointment_reference ? ` · visit ${complaint.appointment_reference}` : ''}
                </p>
                {complaint.resolution_note && (
                  <p className="mt-2 rounded-xl bg-sage-50/80 px-3 py-2 text-[0.82rem] text-forest-900">
                    {complaint.resolution_note}
                  </p>
                )}
              </div>
              <div className="w-full max-w-xs space-y-2">
                <input
                  className="field-input py-2 text-[0.82rem]"
                  placeholder="Handling note"
                  aria-label={`Note for ${complaint.reference}`}
                  value={notes[complaint.id] || ''}
                  onChange={(event) =>
                    setNotes((current) => ({ ...current, [complaint.id]: event.target.value }))
                  }
                />
                <div className="flex flex-wrap gap-2">
                  {(nextStatuses[complaint.status] || []).map(([value, label]) => (
                    <Button
                      key={value}
                      size="sm"
                      variant={value === 'dismissed' ? 'danger' : 'secondary'}
                      loading={busy === complaint.id}
                      onClick={() => void move(complaint, value)}
                    >
                      {label}
                    </Button>
                  ))}
                </div>
              </div>
            </div>
          </article>
        ))}
      </div>

      {complaints && (
        <LoadMore
          shown={complaints.length}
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
