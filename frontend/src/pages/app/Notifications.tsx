import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { Alert, Badge, Button, EmptyState, PageLoader } from '../../components/ui'
import { api, type NotificationItem } from '../../lib/api'
import { formatDateTime } from '../../lib/format'

export default function Notifications() {
  const [items, setItems] = useState<NotificationItem[] | null>(null)
  const [unread, setUnread] = useState(0)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  function load() {
    setError('')
    api
      .notifications()
      .then((feed) => {
        setItems(feed.results)
        setUnread(feed.unread)
      })
      .catch(() => setError('We could not load your notifications. Refresh the page to try again.'))
  }

  useEffect(() => {
    load()
  }, [])

  async function markAll() {
    setBusy(true)
    try {
      await api.markAllNotificationsRead()
      setItems((current) =>
        (current || []).map((item) => ({ ...item, is_read: true })),
      )
      setUnread(0)
    } catch {
      setError('Could not mark notifications as read. Try again.')
    } finally {
      setBusy(false)
    }
  }

  async function markOne(item: NotificationItem) {
    if (item.is_read) return
    try {
      await api.markNotificationRead(item.id)
      setItems((current) =>
        (current || []).map((row) => (row.id === item.id ? { ...row, is_read: true } : row)),
      )
      setUnread((current) => Math.max(current - 1, 0))
    } catch {
      setError('Could not update this notification.')
    }
  }

  if (!items && !error) return <PageLoader label="Loading notifications" />

  return (
    <div className="space-y-6">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">Your account</p>
          <h1 className="mt-2 font-display text-[2.1rem] leading-[1.08] tracking-[-0.02em] text-forest-950 sm:text-[2.5rem]">
            Notifications
          </h1>
          <p className="mt-2 max-w-xl text-[0.92rem] leading-relaxed text-muted">
            Visit changes, payment updates and account notices. These messages never contain
            clinical notes.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Badge tone={unread ? 'gold' : 'sage'}>{unread} unread</Badge>
          {unread > 0 && (
            <Button variant="secondary" size="sm" loading={busy} onClick={() => void markAll()}>
              Mark all read
            </Button>
          )}
        </div>
      </header>

      {error && <Alert variant="error">{error}</Alert>}

      {items && items.length === 0 && (
        <EmptyState
          title="No notifications yet"
          description="When a visit is booked, assigned, moved or paid, a short notice appears here."
        />
      )}

      <div className="space-y-2">
        {(items || []).map((item) => (
          <article
            key={item.id}
            className={`rounded-2xl px-4 py-3 ring-1 ${
              item.is_read
                ? 'bg-white/70 ring-forest-950/[0.06]'
                : 'bg-white ring-sage-300/70 shadow-sm'
            }`}
          >
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div className="min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="text-[0.9rem] font-medium text-forest-950">{item.title}</h2>
                  <Badge tone={item.is_read ? 'muted' : 'sage'}>{item.kind_label}</Badge>
                </div>
                <p className="mt-1 text-[0.84rem] leading-relaxed text-muted">{item.body}</p>
                <p className="mt-1 text-[0.72rem] text-muted">{formatDateTime(item.created_at)}</p>
              </div>
              <div className="flex shrink-0 items-center gap-2">
                {item.link && (
                  <Link
                    to={item.link}
                    onClick={() => void markOne(item)}
                    className="text-[0.78rem] font-medium text-forest-800 hover:underline"
                  >
                    Open
                  </Link>
                )}
                {!item.is_read && (
                  <Button variant="ghost" size="sm" onClick={() => void markOne(item)}>
                    Mark read
                  </Button>
                )}
              </div>
            </div>
          </article>
        ))}
      </div>
    </div>
  )
}
