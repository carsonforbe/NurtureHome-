import { useState, type FormEvent } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import AuthLayout from '../components/AuthLayout'
import { Eye, EyeOff } from '../components/icons'
import { Alert, Button, Input } from '../components/ui'
import { api, ApiError } from '../lib/api'

export default function ResetPassword() {
  const [params] = useSearchParams()
  const token = params.get('token') || ''
  const navigate = useNavigate()
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState('')
  const [fields, setFields] = useState<Record<string, string>>({})
  const [loading, setLoading] = useState(false)
  const [done, setDone] = useState(false)

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError('')
    setFields({})
    if (password !== confirm) {
      setFields({ confirm: 'The two passwords do not match.' })
      return
    }
    setLoading(true)
    try {
      await api.confirmPasswordReset(token, password)
      setDone(true)
    } catch (caught) {
      if (caught instanceof ApiError) {
        setError(caught.message)
        setFields(caught.fields)
      } else {
        setError('We could not reset your password. Check your connection and try again.')
      }
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthLayout
      eyebrow="Account recovery"
      title="Choose a new password."
      description="For your security, all other devices will be signed out."
    >
      {!token ? (
        <div className="space-y-5">
          <Alert variant="error">This reset link is missing its token. Request a new link.</Alert>
          <Link
            to="/forgot-password"
            className="inline-flex h-11 w-full items-center justify-center rounded-full bg-forest-900 text-sm font-medium text-bone"
          >
            Request a new link
          </Link>
        </div>
      ) : done ? (
        <div className="space-y-5">
          <Alert variant="success">Your password has been changed. Sign in with it now.</Alert>
          <Button size="lg" className="w-full" onClick={() => navigate('/login', { replace: true })}>
            Continue to sign in
          </Button>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-5" noValidate>
          {error && <Alert variant="error">{error}</Alert>}
          <Input
            label="New password"
            type={showPassword ? 'text' : 'password'}
            autoComplete="new-password"
            placeholder="At least 10 characters"
            value={password}
            onChange={(event) => setPassword(event.target.value)}
            error={fields.new_password}
            hint="Use at least 10 characters. Avoid common or personal words."
            required
            right={
              <button
                type="button"
                onClick={() => setShowPassword((value) => !value)}
                className="grid h-9 w-9 place-items-center rounded-full text-muted transition hover:bg-forest-50 hover:text-forest-900"
                aria-label={showPassword ? 'Hide password' : 'Show password'}
              >
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            }
          />
          <Input
            label="Confirm new password"
            type={showPassword ? 'text' : 'password'}
            autoComplete="new-password"
            placeholder="Repeat the password"
            value={confirm}
            onChange={(event) => setConfirm(event.target.value)}
            error={fields.confirm}
            required
          />
          <Button type="submit" size="lg" className="w-full" loading={loading}>
            Set new password
          </Button>
        </form>
      )}
      <p className="mt-7 text-center text-sm text-muted">
        <Link to="/login" className="link-quiet">
          Back to sign in
        </Link>
      </p>
    </AuthLayout>
  )
}
