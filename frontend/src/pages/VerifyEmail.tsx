import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { api, ApiError } from '../lib/api'
import { Alert, Button, Logo, Spinner } from '../components/ui'

type State = 'working' | 'done' | 'error' | 'missing'

export default function VerifyEmail() {
  const [params] = useSearchParams()
  const token = params.get('token') || ''
  const [state, setState] = useState<State>(token ? 'working' : 'missing')
  const [message, setMessage] = useState('')
  const started = useRef(false)

  useEffect(() => {
    if (!token || started.current) return
    started.current = true
    api
      .verifyEmail(token)
      .then((result) => {
        setMessage(`${result.email} is confirmed.`)
        setState('done')
      })
      .catch((caught) => {
        setMessage(
          caught instanceof ApiError
            ? caught.message
            : 'We could not confirm this email. Request a new link from your profile.',
        )
        setState('error')
      })
  }, [token])

  return (
    <main className="app-surface flex min-h-screen items-center justify-center px-5 py-12">
      <div className="w-full max-w-md rounded-[2rem] bg-white p-7 text-center ring-1 ring-forest-950/[0.07] sm:p-9">
        <Logo />
        <p className="eyebrow mt-7 justify-center">Email confirmation</p>
        <h1 className="mt-2 font-display text-[1.8rem] leading-tight text-forest-950">
          {state === 'done' ? 'Your email is confirmed.' : 'Confirm your email'}
        </h1>

        {state === 'working' && (
          <p className="mt-4 flex items-center justify-center gap-2 text-[0.88rem] text-muted">
            <Spinner className="h-4 w-4" /> Checking your link…
          </p>
        )}
        {state === 'done' && (
          <div className="mt-4 space-y-4">
            <Alert variant="success">{message}</Alert>
            <Link
              to="/app"
              className="inline-flex h-11 items-center justify-center rounded-full bg-forest-900 px-5 text-[0.88rem] font-medium text-bone hover:bg-forest-800"
            >
              Go to my account
            </Link>
          </div>
        )}
        {state === 'missing' && (
          <div className="mt-4 space-y-4">
            <Alert variant="warning">This page needs the link from your email.</Alert>
            <Link to="/app/profile" className="link-quiet">
              Open my profile to request a new link
            </Link>
          </div>
        )}
        {state === 'error' && (
          <div className="mt-4 space-y-4">
            <Alert variant="error">{message}</Alert>
            <Button type="button" variant="secondary" onClick={() => window.location.assign('/app/profile')}>
              Open my profile
            </Button>
          </div>
        )}
      </div>
    </main>
  )
}
