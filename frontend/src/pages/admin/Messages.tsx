import { useEffect, useState } from 'react'
import { useAuth } from '../../context/AuthContext'
import { Alert, Badge, Button, EmptyState, Spinner } from '../../components/ui'
import { api, ApiError, type OutboundMessage, type Paged } from '../../lib/api'
import { formatDateTime } from '../../lib/format'

const statusTone: Record<string, 'sage' | 'gold' | 'emerald' | 'muted'> = {
  sent: 'sage',
  queued: 'gold',
  failed: 'muted',
  skipped: 'muted',
  suppressed: 'muted',
}

export default function Messages() {
  const { user } = useAuth()
  const [data, setData] = useState<Paged<OutboundMessage> | null>(null)
  const [page, setPage] = useState(1)
  const [channel, setChannel] = useState('')
  const [status, setStatus] = useState('')
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState('')
  const [reloadKey, setReloadKey] = useState(0)

  useEffect(() => {
    if (user?.role !== 'admin') return
    setError('')
    api
      .messageDeliveries({
        page,
        page_size: 25,
        channel: channel || undefined,
        status: status || undefined,
      })
      .then(setData)
      .catch(() => setError('We could not load the message log. Refresh the page to try again.'))
  }, [user?.role, page, channel, status, reloadKey])

  if (!user) return null
  if (user.role !== 'admin') {
    return (
      <div className="space-y-6">
        <h1 className="font-display text-[2rem] text-forest-950">Messages</h1>
        <Alert variant="info">Only administrators can see the delivery log.</Alert>
      </div>
    )
  }

  async function retry(message: OutboundMessage) {
    setBusy(message.id)
    setActionError('')
    setNotice('')
    try {
      const updated = await api.retryDelivery(message.id)
      setNotice(
        updated.status === 'sent'
          ? `Sent to ${updated.to_address}.`
          : `Tried ${updated.to_address}: ${updated.status_label.toLowerCase()}.`,
      )
      setReloadKey((current) => current + 1)
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught.message : 'Could not retry this message.')
    } finally {
      setBusy('')
    }
  }

  async function runReminders() {
    setBusy('reminders')
    setActionError('')
    setNotice('')
    try {
      const result = await api.runVisitReminders()
      setNotice(
        `Reminder sweep finished: ${result.queued} visit${result.queued === 1 ? '' : 's'} queued, ${result.skipped} skipped.`,
      )
      setReloadKey((current) => current + 1)
    } catch (caught) {
      setActionError(
        caught instanceof ApiError ? caught.message : 'Could not run the reminder sweep.',
      )
    } finally {
      setBusy('')
    }
  }

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <p className="eyebrow">Email and SMS</p>
          <h1 className="mt-2 font-display text-[2.1rem] leading-tight tracking-[-0.02em] text-forest-950 sm:text-[2.5rem]">
            Messages
          </h1>
          <p className="mt-2 max-w-2xl text-[0.9rem] leading-relaxed text-muted">
            Every booking notice, reminder and failure is written here. Messages never carry
            clinical detail. SMS stays switched off until a gateway is configured.
          </p>
        </div>
        <Button
          type="button"
          variant="secondary"
          loading={busy === 'reminders'}
          onClick={() => void runReminders()}
        >
          Send reminders now
        </Button>
      </header>

      {error && <Alert variant="error">{error}</Alert>}
      {actionError && <Alert variant="error">{actionError}</Alert>}
      {notice && <Alert variant="success">{notice}</Alert>}

      <div className="flex flex-wrap gap-2">
        <select
          aria-label="Channel"
          className="field-input w-auto py-2 text-[0.84rem]"
          value={channel}
          onChange={(event) => {
            setChannel(event.target.value)
            setPage(1)
          }}
        >
          <option value="">All channels</option>
          <option value="email">Email</option>
          <option value="sms">SMS</option>
        </select>
        <select
          aria-label="Delivery state"
          className="field-input w-auto py-2 text-[0.84rem]"
          value={status}
          onChange={(event) => {
            setStatus(event.target.value)
            setPage(1)
          }}
        >
          <option value="">All states</option>
          <option value="sent">Sent</option>
          <option value="queued">Queued</option>
          <option value="failed">Failed</option>
          <option value="skipped">Skipped</option>
          <option value="suppressed">Not sent by preference</option>
        </select>
      </div>

      {!data && !error && (
        <div className="flex items-center gap-3 py-16 text-sm text-muted">
          <Spinner className="h-5 w-5" /> Loading the message log…
        </div>
      )}

      {data && data.results.length === 0 && (
        <EmptyState
          title="No messages yet"
          description="A booking, assignment or reminder will create the first email or SMS."
        />
      )}

      {data && data.results.length > 0 && (
        <section className="space-y-3">
          <p className="text-[0.76rem] text-muted">
            {data.count} message{data.count === 1 ? '' : 's'} · page {data.page} of {data.pages}
          </p>
          <div className="space-y-3">
            {data.results.map((message) => (
              <article
                key={message.id}
                className="rounded-2xl bg-white p-4 ring-1 ring-forest-950/[0.07]"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <Badge tone={statusTone[message.status] || 'muted'}>{message.status_label}</Badge>
                      <span className="text-[0.72rem] font-medium uppercase tracking-[0.1em] text-muted">
                        {message.channel_label}
                      </span>
                      <span className="text-[0.78rem] text-forest-900">{message.kind_label}</span>
                    </div>
                    <p className="mt-1.5 break-words text-[0.86rem] font-medium text-forest-950">
                      {message.to_address}
                      {message.user_name ? ` · ${message.user_name}` : ''}
                    </p>
                    <p className="mt-0.5 text-[0.74rem] text-muted">
                      {message.appointment_reference ? `${message.appointment_reference} · ` : ''}
                      queued {formatDateTime(message.queued_at)} · attempts {message.attempts}
                      {message.sent_at ? ` · sent ${formatDateTime(message.sent_at)}` : ''}
                    </p>
                  </div>
                  {message.is_retryable && (
                    <Button
                      type="button"
                      variant="ghost"
                      size="sm"
                      loading={busy === message.id}
                      onClick={() => void retry(message)}
                    >
                      Try again
                    </Button>
                  )}
                </div>
                {message.last_error && (
                  <p className="mt-2 rounded-xl bg-amber-50 px-3 py-2 text-[0.76rem] leading-relaxed text-amber-900">
                    {message.last_error}
                  </p>
                )}
                <details className="mt-2">
                  <summary className="cursor-pointer text-[0.76rem] font-medium text-forest-800">
                    Read the message
                  </summary>
                  <p className="mt-2 whitespace-pre-line rounded-xl bg-sage-50/70 px-3 py-2 text-[0.78rem] leading-relaxed text-forest-900/85">
                    {message.subject ? `${message.subject}\n\n` : ''}
                    {message.body}
                  </p>
                </details>
              </article>
            ))}
          </div>
          <div className="flex items-center justify-between gap-3">
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={!data.previous}
              onClick={() => setPage((current) => Math.max(current - 1, 1))}
            >
              Newer
            </Button>
            <Button
              type="button"
              variant="secondary"
              size="sm"
              disabled={!data.next}
              onClick={() => setPage((current) => current + 1)}
            >
              Older
            </Button>
          </div>
        </section>
      )}
    </div>
  )
}
