import { useCallback, useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { api, type NotificationFeed } from '../lib/api'
import { Bell } from './icons'
import { Spinner } from './ui'

const POLL_MS = 60_000

export default function NotificationBell({ light = false }: { light?: boolean }) {
  const navigate = useNavigate()
  const [open, setOpen] = useState(false)
  const [unread, setUnread] = useState(0)
  const [feed, setFeed] = useState<NotificationFeed | null>(null)
  const [loading, setLoading] = useState(false)
  const panel = useRef<HTMLDivElement | null>(null)

  const refreshCount = useCallback(() => {
    api
      .notificationUnread()
      .then((result) => setUnread(result.unread))
      .catch(() => undefined)
  }, [])

  const loadFeed = useCallback(() => {
    setLoading(true)
    api
      .notifications()
      .then((result) => {
        setFeed(result)
        setUnread(result.unread)
      })
      .catch(() => undefined)
      .finally(() => setLoading(false))
  }, [])

  useEffect(() => {
    refreshCount()
    const timer = window.setInterval(refreshCount, POLL_MS)
    return () => window.clearInterval(timer)
  }, [refreshCount])

  useEffect(() => {
    if (!open) return
    loadFeed()
    function onPointer(event: MouseEvent) {
      if (panel.current && !panel.current.contains(event.target as Node)) setOpen(false)
    }
    function onKey(event: KeyboardEvent) {
      if (event.key === 'Escape') setOpen(false)
    }
    document.addEventListener('mousedown', onPointer)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onPointer)
      document.removeEventListener('keydown', onKey)
    }
  }, [open, loadFeed])

  async function openItem(id: string, link: string, isRead: boolean) {
    setOpen(false)
    if (!isRead) {
      try {
        await api.markNotificationRead(id)
        setUnread((current) => Math.max(current - 1, 0))
      } catch {
        // The link still works if the read marker fails.
      }
    }
    if (link) navigate(link)
    else navigate('/app/notifications')
  }

  async function markAll() {
    try {
      await api.markAllNotificationsRead()
      setUnread(0)
      setFeed((current) =>
        current
          ? { ...current, unread: 0, results: current.results.map((item) => ({ ...item, is_read: true })) }
          : current,
      )
    } catch {
      // Leave the list as it is; the user can try again.
    }
  }

  return (
    <div className="relative" ref={panel}>
      <button
        type="button"
        onClick={() => setOpen((current) => !current)}
        aria-label={unread ? `Notifications, ${unread} unread` : 'Notifications'}
        aria-expanded={open}
        className={`relative grid h-9 w-9 place-items-center rounded-full transition ${
          light
            ? 'text-bone/70 ring-1 ring-bone/15 hover:bg-bone/10 hover:text-bone'
            : 'text-forest-800 ring-1 ring-forest-900/10 hover:bg-forest-900/[0.06]'
        }`}
      >
        <Bell className="h-[1.05rem] w-[1.05rem]" />
        {unread > 0 && (
          <span className="absolute -right-0.5 -top-0.5 grid h-[1.15rem] min-w-[1.15rem] place-items-center rounded-full bg-[#12A6B8] px-1 text-[0.62rem] font-semibold text-white">
            {unread > 9 ? '9+' : unread}
          </span>
        )}
      </button>

      {open && (
        <div
          role="dialog"
          aria-label="Notifications"
          className="absolute right-0 z-50 mt-2 w-[20rem] max-w-[calc(100vw-2.5rem)] overflow-hidden rounded-2xl bg-white text-left shadow-xl ring-1 ring-forest-950/10"
        >
          <div className="flex items-center justify-between border-b border-forest-900/[0.07] px-4 py-3">
            <p className="text-[0.78rem] font-semibold uppercase tracking-[0.12em] text-muted">
              Notifications
            </p>
            {unread > 0 && (
              <button
                type="button"
                onClick={() => void markAll()}
                className="text-[0.74rem] font-medium text-forest-800 hover:underline"
              >
                Mark all read
              </button>
            )}
          </div>

          <div className="max-h-[22rem] overflow-y-auto">
            {loading && !feed && (
              <div className="flex items-center gap-2 px-4 py-6 text-[0.82rem] text-muted">
                <Spinner className="h-4 w-4" /> Loading…
              </div>
            )}
            {feed && feed.results.length === 0 && (
              <p className="px-4 py-6 text-[0.84rem] text-muted">
                No notifications yet. Visit changes and payment updates appear here.
              </p>
            )}
            {feed?.results.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => void openItem(item.id, item.link, item.is_read)}
                className={`block w-full border-b border-forest-900/[0.05] px-4 py-3 text-left transition last:border-0 hover:bg-sage-50 ${
                  item.is_read ? 'bg-white' : 'bg-sage-50/60'
                }`}
              >
                <span className="flex items-start gap-2">
                  <span
                    className={`mt-1.5 h-1.5 w-1.5 shrink-0 rounded-full ${
                      item.is_read ? 'bg-transparent' : 'bg-[#12A6B8]'
                    }`}
                  />
                  <span className="min-w-0">
                    <span className="block text-[0.84rem] font-medium text-forest-950">
                      {item.title}
                    </span>
                    <span className="mt-0.5 block text-[0.78rem] leading-snug text-muted">
                      {item.body}
                    </span>
                  </span>
                </span>
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={() => {
              setOpen(false)
              navigate('/app/notifications')
            }}
            className="block w-full border-t border-forest-900/[0.07] px-4 py-3 text-center text-[0.8rem] font-medium text-forest-900 hover:bg-sage-50"
          >
            See all notifications
          </button>
        </div>
      )}
    </div>
  )
}
