import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import AuthLayout from '../components/AuthLayout'
import { Eye, EyeOff } from '../components/icons'
import { Alert, Button, Input } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import { ApiError } from '../lib/api'

export default function Register() {
  const { register } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({
    full_name: '',
    email: '',
    phone: '',
    password: '',
    confirm: '',
  })
  const [accepted, setAccepted] = useState(false)
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState('')
  const [fields, setFields] = useState<Record<string, string>>({})
  const [loading, setLoading] = useState(false)

  function update(field: keyof typeof form, value: string) {
    setForm((current) => ({ ...current, [field]: value }))
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError('')
    setFields({})

    if (form.password !== form.confirm) {
      setFields({ confirm: 'The two passwords do not match.' })
      return
    }
    if (!accepted) {
      setError('Please accept the terms to create your account.')
      return
    }

    setLoading(true)
    try {
      await register({
        full_name: form.full_name.trim(),
        email: form.email.trim(),
        phone: form.phone.trim(),
        password: form.password,
        accepted_terms: accepted,
      })
      navigate('/app', { replace: true })
    } catch (caught) {
      if (caught instanceof ApiError) {
        setError(caught.message)
        setFields(caught.fields)
      } else {
        setError('We could not create your account. Check your connection and try again.')
      }
    } finally {
      setLoading(false)
    }
  }

  return (
    <AuthLayout
      eyebrow="Create your account"
      title="Care begins with a conversation."
      description="Register as a patient or family member. You can add another person's details when booking, with their consent."
    >
      <form onSubmit={handleSubmit} className="space-y-4" noValidate>
        {error && <Alert variant="error">{error}</Alert>}
        <Input
          label="Full name"
          autoComplete="name"
          placeholder="e.g. Wanjiku Kamau"
          value={form.full_name}
          onChange={(event) => update('full_name', event.target.value)}
          error={fields.full_name}
          required
        />
        <div className="grid gap-4 sm:grid-cols-2">
          <Input
            label="Email address"
            type="email"
            autoComplete="email"
            placeholder="you@example.com"
            value={form.email}
            onChange={(event) => update('email', event.target.value)}
            error={fields.email}
            required
          />
          <Input
            label="Mobile number"
            type="tel"
            autoComplete="tel"
            placeholder="0712 345 678"
            value={form.phone}
            onChange={(event) => update('phone', event.target.value)}
            error={fields.phone}
            hint="Kenyan mobile number"
            required
          />
        </div>
        <Input
          label="Password"
          type={showPassword ? 'text' : 'password'}
          autoComplete="new-password"
          placeholder="At least 10 characters"
          value={form.password}
          onChange={(event) => update('password', event.target.value)}
          error={fields.password}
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
          label="Confirm password"
          type={showPassword ? 'text' : 'password'}
          autoComplete="new-password"
          placeholder="Repeat your password"
          value={form.confirm}
          onChange={(event) => update('confirm', event.target.value)}
          error={fields.confirm}
          required
        />

        <div className="rounded-2xl bg-sage-50 px-4 py-4 ring-1 ring-inset ring-sage-200">
          <label className="flex cursor-pointer items-start gap-3 text-[0.82rem] leading-relaxed text-forest-950/80">
            <input
              type="checkbox"
              checked={accepted}
              onChange={(event) => setAccepted(event.target.checked)}
              className="mt-0.5 h-4 w-4 rounded border-forest-900/25 text-forest-800 accent-forest-800"
            />
            <span>
              I agree to the Nurture Homecare Services terms of service and privacy notice. I
              understand that this platform is not for emergencies.
            </span>
          </label>
        </div>

        <Button type="submit" size="lg" className="w-full" loading={loading}>
          Create account
        </Button>
      </form>

      <p className="mt-6 text-center text-sm text-muted">
        Already have an account?{' '}
        <Link to="/login" className="font-semibold text-forest-800 underline decoration-forest-300 underline-offset-4 hover:text-forest-950">
          Sign in
        </Link>
      </p>
    </AuthLayout>
  )
}
