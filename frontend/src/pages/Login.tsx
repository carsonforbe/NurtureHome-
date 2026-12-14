import { useState, type FormEvent } from 'react'
import { Link, useLocation, useNavigate } from 'react-router-dom'
import AuthLayout from '../components/AuthLayout'
import { Eye, EyeOff } from '../components/icons'
import { Alert, Button, Input } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import { ApiError } from '../lib/api'

interface LocationState {
  from?: string
  message?: string
}

export default function Login() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const location = useLocation()
  const routeState = location.state as LocationState | null
  const from = routeState?.from || '/app'

  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState('')
  const [fields, setFields] = useState<Record<string, string>>({})
  const [loading, setLoading] = useState(false)

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setLoading(true)
    setError('')
    setFields({})
    try {
      const result = await login(email.trim(), password)
      if (result.mfa_required && result.mfa_token) {
        navigate('/mfa', {
          state: {
            mfaToken: result.mfa_token,
            setupRequired: !!result.setup_required,
            email: email.trim(),
          },
        })
        return
      }
      navigate(from, { replace: true })
    } catch (caught) {
      if (caught instanceof ApiError) {
        setError(caught.message)
        setFields(caught.fields)
      } else {
        setError('We could not sign you in. Check your connection and try again.')
      }
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthLayout
      eyebrow="Welcome back"
      title="Sign in to Nurture Homecare"
      description="Access your account, appointments and security settings."
    >
      <form onSubmit={handleSubmit} className="space-y-5" noValidate>
        {routeState?.message && !error && (
          <Alert variant="success">{routeState.message}</Alert>
        )}
        {error && <Alert variant="error">{error}</Alert>}
        <Input
          label="Email address"
          type="email"
          autoComplete="email"
          placeholder="you@example.com"
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          error={fields.email}
          required
        />
        <Input
          label="Password"
          type={showPassword ? 'text' : 'password'}
          autoComplete="current-password"
          placeholder="Your password"
          value={password}
          onChange={(event) => setPassword(event.target.value)}
          error={fields.password}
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
        <div className="flex justify-end">
          <Link to="/forgot-password" className="text-[0.82rem] font-medium text-forest-700 hover:text-forest-950">
            Forgot your password?
          </Link>
        </div>
        <Button type="submit" size="lg" className="w-full" loading={loading}>
          Sign in
        </Button>
      </form>

      <p className="mt-7 text-center text-sm text-muted">
        New to Nurture Homecare?{' '}
        <Link to="/register" className="font-semibold text-forest-800 underline decoration-forest-300 underline-offset-4 hover:text-forest-950">
          Create an account
        </Link>
      </p>

      <div className="mt-10 border-t border-forest-900/10 pt-6 text-[0.78rem] leading-relaxed text-muted">
        Nurses and administrators must use an authenticator app. You will set it up on your first
        sign-in.
      </div>
    </AuthLayout>
  )
}
