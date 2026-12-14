import { useEffect, useState } from 'react'

type BeforeInstallPromptEvent = Event & {
  prompt: () => Promise<void>
  userChoice: Promise<{ outcome: 'accepted' | 'dismissed' }>
}

export default function InstallPrompt() {
  const [deferred, setDeferred] = useState<BeforeInstallPromptEvent | null>(null)
  const [dismissed, setDismissed] = useState(false)

  const isIos =
    typeof window !== 'undefined' && /iphone|ipad|ipod/i.test(window.navigator.userAgent)
  const isStandalone =
    typeof window !== 'undefined' && window.matchMedia('(display-mode: standalone)').matches
  const showIosHint = isIos && !isStandalone

  useEffect(() => {
    const handler = (e: Event) => {
      e.preventDefault()
      setDeferred(e as BeforeInstallPromptEvent)
    }
    window.addEventListener('beforeinstallprompt', handler)
    return () => window.removeEventListener('beforeinstallprompt', handler)
  }, [])

  if (dismissed) return null

  if (deferred) {
    return (
      <div className="fixed bottom-4 left-4 right-4 z-50 mx-auto max-w-md rounded-2xl border border-forest-200 bg-white p-4 shadow-lg">
        <div className="flex items-center justify-between gap-3">
          <div>
            <p className="font-semibold text-ink">Install Nurture Homecare</p>
            <p className="text-sm text-muted">Add the app to your home screen for quick access.</p>
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              className="rounded-lg bg-forest-700 px-3 py-2 text-sm font-medium text-white"
              onClick={async () => {
                await deferred.prompt()
                setDeferred(null)
              }}
            >
              Install
            </button>
            <button
              type="button"
              className="rounded-lg border border-forest-200 px-3 py-2 text-sm font-medium text-muted"
              onClick={() => setDismissed(true)}
            >
              Not now
            </button>
          </div>
        </div>
      </div>
    )
  }

  if (showIosHint) {
    return (
      <div className="fixed bottom-4 left-4 right-4 z-50 mx-auto max-w-md rounded-2xl border border-forest-200 bg-white p-4 shadow-lg">
        <div className="flex items-center justify-between gap-3">
          <p className="text-sm text-muted">
            Tap the Share button, then "Add to Home Screen" to install this app.
          </p>
          <button
            type="button"
            className="rounded-lg border border-forest-200 px-3 py-2 text-sm font-medium text-muted"
            onClick={() => setDismissed(true)}
          >
            OK
          </button>
        </div>
      </div>
    )
  }

  return null
}