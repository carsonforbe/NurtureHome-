import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import AuthLayout from '../components/AuthLayout'
import { Alert, Button, Input } from '../components/ui'
import { api, ApiError } from '../lib/api'

export default function ForgotPassword() {
  const [email, setEmail] = useState('')
  const [sent, setSent] = useState(false)
  const [error, setError] = useState('')
  const [fieldError, setFieldError] = useState('')
  const [loading, setLoading] = useState(false)

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError('')
    setFieldError('')
    setLoading(true)
    try {
      await api.requestPasswordReset(email.trim())
      setSent(true)
    } catch (caught) {
      if (caught instanceof ApiError) {
        setError(caught.message)
        setFieldError(caught.fields.email || '')
      } else {
        setError('We could not send the reset link. Check your connection and try again.')
      }
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthLayout
      eyebrow="Account recovery"
      title="Reset your password."
      description="We will email you a secure link. The link works once and expires after one hour."
    >
      {sent ? (
        <div className="space-y-5">
          <Alert variant="success">
            If an account matches that email, a reset link has been sent. Check your inbox and spam
            folder.
          </Alert>
          <Link
            to="/login"
            className="inline-flex h-11 w-full items-center justify-center rounded-full bg-forest-900 text-sm font-medium text-bone transition hover:bg-forest-800"
          >
            Back to sign in
          </Link>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="space-y-5" noValidate>
          {error && <Alert variant="error">{error}</Alert>}
          <Input
            label="Email address"
            type="email"
            autoComplete="email"
            placeholder="you@example.com"
            value={email}
            onChange={(event) => setEmail(event.target.value)}
            error={fieldError}
            required
          />
          <Button type="submit" size="lg" className="w-full" loading={loading}>
            Send reset link
          </Button>
        </form>
      )}
      <p className="mt-7 text-center text-sm text-muted">
        Remembered it?{' '}
        <Link to="/login" className="link-quiet">
          Sign in
        </Link>
      </p>
    </AuthLayout>
  )
}
