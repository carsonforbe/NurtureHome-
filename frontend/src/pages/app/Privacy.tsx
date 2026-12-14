import { useEffect, useState } from 'react'
import { Alert, Badge, Button } from '../../components/ui'
import { api, ApiError, type DataRequest } from '../../lib/api'
import { formatDate } from '../../lib/format'

const requestTypes = [
  ['export', 'Send me a copy of my data'],
  ['correction', 'Correct something in my data'],
  ['erasure', 'Delete my data'],
] as const

const help: Record<string, string> = {
  export: 'Download your copy at once with the button below. You can also ask us to send it.',
  correction:
    'Tell us what is wrong. We will correct it, or write back with the reason we cannot.',
  erasure:
    'We remove what we may. Clinical and payment records stay for the period the law sets, and we will explain that in our answer.',
}

export default function Privacy() {
  const [requests, setRequests] = useState<DataRequest[] | null>(null)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')
  const [type, setType] = useState<(typeof requestTypes)[number][0]>('export')
  const [details, setDetails] = useState('')
  const [busy, setBusy] = useState('')

  function load() {
    api
      .myDataRequests()
      .then(setRequests)
      .catch(() => setError('We could not load your requests. Refresh the page to try again.'))
  }

  useEffect(() => {
    load()
  }, [])

  async function download() {
    setBusy('download')
    setError('')
    setNotice('')
    try {
      const name = await api.exportMyData()
      setNotice(`Your copy is ready: ${name}.`)
    } catch {
      setError('We could not build your copy. Try again in a moment.')
    } finally {
      setBusy('')
    }
  }

  async function submit(event: React.FormEvent) {
    event.preventDefault()
    setBusy('submit')
    setError('')
    setNotice('')
    try {
      const created = await api.createDataRequest(type, details.trim())
      setRequests((current) => [created, ...(current || [])])
      setDetails('')
      setNotice(`Request ${created.reference} received. We answer within 30 days.`)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not send this request.')
    } finally {
      setBusy('')
    }
  }

  return (
    <div className="space-y-6">
      <header>
        <p className="eyebrow">Your data</p>
        <h1 className="mt-2 font-display text-[2.1rem] leading-[1.08] tracking-[-0.02em] text-forest-950 sm:text-[2.5rem]">
          Privacy and your data
        </h1>
        <p className="mt-2 max-w-2xl text-[0.92rem] leading-relaxed text-muted">
          You may ask for a copy of your data, ask us to correct it, or ask us to delete it. We
          answer within 30 days. Home visits are planned care, not emergency care.
        </p>
      </header>

      {error && <Alert variant="error">{error}</Alert>}
      {notice && <Alert variant="success">{notice}</Alert>}

      <section className="rounded-3xl bg-white p-5 ring-1 ring-forest-950/[0.07] sm:p-6">
        <h2 className="font-display text-lg text-forest-950">Download my data</h2>
        <p className="mt-1 text-[0.84rem] leading-relaxed text-muted">
          A JSON file with your account, care circle, visits, payments and consent records.
        </p>
        <Button className="mt-4" loading={busy === 'download'} onClick={() => void download()}>
          Download my copy
        </Button>
      </section>

      <form
        onSubmit={(event) => void submit(event)}
        className="rounded-3xl bg-white p-5 ring-1 ring-forest-950/[0.07] sm:p-6"
      >
        <h2 className="font-display text-lg text-forest-950">Make a request</h2>
        <div className="mt-4 space-y-3">
          {requestTypes.map(([value, label]) => (
            <label
              key={value}
              className={`flex cursor-pointer gap-3 rounded-2xl border p-3 transition ${
                type === value
                  ? 'border-forest-900/30 bg-sage-50'
                  : 'border-forest-900/10 bg-white'
              }`}
            >
              <input
                type="radio"
                name="request_type"
                value={value}
                checked={type === value}
                onChange={() => setType(value)}
                className="mt-1"
              />
              <span>
                <span className="block text-[0.86rem] font-medium text-forest-950">{label}</span>
                <span className="mt-0.5 block text-[0.78rem] leading-relaxed text-muted">
                  {help[value]}
                </span>
              </span>
            </label>
          ))}
        </div>
        <label className="mt-4 block text-[0.8rem] font-medium text-forest-900">
          Details (optional)
          <textarea
            className="field-input mt-1.5 min-h-24 py-2 text-[0.86rem]"
            maxLength={2000}
            value={details}
            onChange={(event) => setDetails(event.target.value)}
            placeholder="Tell us what you need."
          />
        </label>
        <Button type="submit" className="mt-4" loading={busy === 'submit'}>
          Send request
        </Button>
      </form>

      <section className="space-y-3">
        <h2 className="text-[0.7rem] font-semibold uppercase tracking-[0.18em] text-muted">
          Your requests
        </h2>
        {requests && requests.length === 0 && (
          <p className="rounded-2xl bg-white p-4 text-[0.84rem] text-muted ring-1 ring-forest-950/[0.06]">
            No requests yet.
          </p>
        )}
        {(requests || []).map((row) => (
          <article key={row.id} className="rounded-2xl bg-white p-4 ring-1 ring-forest-950/[0.07]">
            <div className="flex flex-wrap items-center gap-2">
              <Badge tone={row.status === 'completed' ? 'emerald' : row.status === 'refused' ? 'muted' : 'gold'}>
                {row.status_label}
              </Badge>
              <span className="font-mono text-[0.7rem] text-muted">{row.reference}</span>
            </div>
            <p className="mt-1.5 text-[0.86rem] font-medium text-forest-950">
              {row.request_type_label}
            </p>
            <p className="text-[0.76rem] text-muted">
              Received {formatDate(row.received_at.slice(0, 10))} · answer due{' '}
              {formatDate(row.due_at.slice(0, 10))}
              {row.is_overdue ? ' · overdue' : ''}
            </p>
            {row.outcome_note && (
              <p className="mt-2 text-[0.8rem] leading-relaxed text-forest-900/85">
                {row.outcome_note}
              </p>
            )}
          </article>
        ))}
      </section>

      <div className="rounded-2xl border border-forest-900/10 bg-sage-50/60 p-4 text-[0.78rem] leading-relaxed text-forest-900/80">
        Clinical and financial records are kept for the period the Data Protection Act, 2019 and
        health-record rules require. An erasure request removes what we may remove, and our written
        answer says what stays and why.
      </div>
    </div>
  )
}
