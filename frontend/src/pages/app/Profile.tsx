import { useEffect, useState, type FormEvent } from 'react'
import { useAuth } from '../../context/AuthContext'
import { Alert, Badge, Button, Input } from '../../components/ui'
import {
  api,
  ApiError,
  type NotificationPreferences,
  type PatientProfile,
} from '../../lib/api'
import { LogOut } from '../../components/icons'

export default function Profile() {
  const { user, refreshUser, logout } = useAuth()
  const [fullName, setFullName] = useState(user?.full_name || '')
  const [phone, setPhone] = useState(user?.phone || '')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [fields, setFields] = useState<Record<string, string>>({})
  const [saved, setSaved] = useState(false)

  const [care, setCare] = useState<PatientProfile | null>(null)
  const [careLoading, setCareLoading] = useState(false)
  const [careSaving, setCareSaving] = useState(false)
  const [careError, setCareError] = useState('')
  const [careFields, setCareFields] = useState<Record<string, string>>({})
  const [careSaved, setCareSaved] = useState(false)

  const [resending, setResending] = useState(false)
  const [emailNotice, setEmailNotice] = useState('')
  const [emailError, setEmailError] = useState('')

  const [prefs, setPrefs] = useState<NotificationPreferences | null>(null)
  const [prefsSaving, setPrefsSaving] = useState(false)
  const [prefsError, setPrefsError] = useState('')
  const [prefsSaved, setPrefsSaved] = useState(false)

  useEffect(() => {
    if (!user) return
    api
      .notificationPreferences()
      .then(setPrefs)
      .catch(() => setPrefsError('We could not load your notification choices.'))
  }, [user])

  useEffect(() => {
    if (user?.role !== 'patient') return
    setCareLoading(true)
    api
      .patientProfile()
      .then(setCare)
      .catch(() => setCareError('We could not load your care details. Refresh the page.'))
      .finally(() => setCareLoading(false))
  }, [user?.role])

  if (!user) return null

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setLoading(true)
    setError('')
    setFields({})
    setSaved(false)
    try {
      await api.updateProfile({ full_name: fullName.trim(), phone: phone.trim() })
      await refreshUser()
      setSaved(true)
    } catch (caught) {
      if (caught instanceof ApiError) {
        setError(caught.message)
        setFields(caught.fields)
      } else {
        setError('Could not save your details. Check your connection and try again.')
      }
    } finally {
      setLoading(false)
    }
  }

  async function saveCareDetails(event: FormEvent) {
    event.preventDefault()
    if (!care) return
    setCareSaving(true)
    setCareError('')
    setCareFields({})
    setCareSaved(false)
    try {
      const updated = await api.updatePatientProfile({
        date_of_birth: care.date_of_birth || null,
        preferred_language: care.preferred_language,
        emergency_contact_name: care.emergency_contact_name,
        emergency_contact_phone: care.emergency_contact_phone,
      })
      setCare(updated)
      setCareSaved(true)
    } catch (caught) {
      if (caught instanceof ApiError) {
        setCareError(caught.message)
        setCareFields(caught.fields)
      } else {
        setCareError('Could not save your care details. Try again.')
      }
    } finally {
      setCareSaving(false)
    }
  }

  async function resendVerification() {
    setResending(true)
    setEmailNotice('')
    setEmailError('')
    try {
      const result = await api.resendEmailVerification()
      setEmailNotice(result.message)
    } catch (caught) {
      setEmailError(
        caught instanceof ApiError
          ? caught.message
          : 'We could not send a new link. Try again in a moment.',
      )
    } finally {
      setResending(false)
    }
  }

  async function savePreferences() {
    if (!prefs) return
    setPrefsSaving(true)
    setPrefsError('')
    setPrefsSaved(false)
    try {
      const updated = await api.updateNotificationPreferences({
        email_enabled: prefs.email_enabled,
        sms_enabled: prefs.sms_enabled,
        visit_reminders: prefs.visit_reminders,
        appointment_updates: prefs.appointment_updates,
      })
      setPrefs(updated)
      setPrefsSaved(true)
    } catch (caught) {
      setPrefsError(
        caught instanceof ApiError ? caught.message : 'Could not save your notification choices.',
      )
    } finally {
      setPrefsSaving(false)
    }
  }

  const roleCopy =
    user.role === 'patient' ? 'Patient' : user.role === 'nurse' ? 'Nurse' : 'Administrator'

  return (
    <div className="space-y-6">
      <header>
        <p className="eyebrow">Your details</p>
        <h1 className="mt-3 font-display text-[2.1rem] leading-[1.1] tracking-[-0.02em] text-forest-950 sm:text-[2.5rem]">
          Profile
        </h1>
        <p className="mt-3 max-w-2xl text-[0.95rem] leading-relaxed text-muted">
          Keep your contact details accurate so care can be coordinated without delay.
        </p>
      </header>

      <section className="rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.07] sm:p-7">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-4">
            <span className="grid h-14 w-14 place-items-center rounded-full bg-forest-900 font-display text-lg text-bone">
              {user.full_name
                .split(' ')
                .filter(Boolean)
                .slice(0, 2)
                .map((part) => part[0]?.toUpperCase())
                .join('')}
            </span>
            <div>
              <p className="font-display text-xl text-forest-950">{user.full_name}</p>
              <p className="text-[0.82rem] text-muted">{user.email}</p>
            </div>
          </div>
          <Badge tone="sage">{roleCopy}</Badge>
        </div>

        <div className="mt-6 border-t border-forest-900/[0.07] pt-6">
          <p className="text-[0.68rem] font-semibold uppercase tracking-[0.16em] text-muted">
            Email address
          </p>
          <div className="mt-1.5 flex flex-wrap items-center justify-between gap-2">
            <p className="text-[0.92rem] text-forest-950">{user.email}</p>
            <Badge tone={user.email_verified ? 'sage' : 'gold'}>
              {user.email_verified ? 'Confirmed' : 'Not confirmed'}
            </Badge>
          </div>
          {!user.email_verified && (
            <div className="mt-3 rounded-2xl bg-sage-50/70 px-4 py-3">
              <p className="text-[0.8rem] leading-relaxed text-forest-900/85">
                Confirm this address so account notices and recovery links reach you. The link
                works once and lasts 24 hours.
              </p>
              {emailNotice && <p className="mt-2 text-[0.8rem] text-forest-800">{emailNotice}</p>}
              {emailError && <p className="mt-2 text-[0.8rem] text-red-700">{emailError}</p>}
              <Button
                type="button"
                variant="secondary"
                size="sm"
                className="mt-3"
                loading={resending}
                onClick={() => void resendVerification()}
              >
                Send confirmation link
              </Button>
            </div>
          )}
          <p className="mt-2 text-[0.72rem] text-muted">
            Contact support to change your sign-in email.
          </p>
        </div>
      </section>

      <section className="rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.07] sm:p-7">
        <h2 className="font-display text-xl text-forest-950">Contact details</h2>
        <p className="mt-1.5 text-[0.86rem] text-muted">
          We use these details only for care coordination and account security.
        </p>

        <form onSubmit={handleSubmit} className="mt-5 space-y-4">
          {error && <Alert variant="error">{error}</Alert>}
          {saved && <Alert variant="success">Your details have been saved.</Alert>}
          <Input
            label="Full name"
            value={fullName}
            onChange={(event) => setFullName(event.target.value)}
            error={fields.full_name}
            autoComplete="name"
            required
          />
          <Input
            label="Mobile number"
            type="tel"
            value={phone}
            onChange={(event) => setPhone(event.target.value)}
            error={fields.phone}
            hint="Kenyan mobile number, for example 0712 345 678."
            autoComplete="tel"
          />
          <div className="flex items-center gap-3">
            <Button type="submit" loading={loading}>
              Save changes
            </Button>
            {saved && <span className="text-[0.8rem] text-muted">Saved just now</span>}
          </div>
        </form>
      </section>

      <section className="rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.07] sm:p-7">
        <h2 className="font-display text-xl text-forest-950">Message preferences</h2>
        <p className="mt-1.5 text-[0.86rem] leading-relaxed text-muted">
          Visit notices, confirmations and reminders are service messages about the care you
          arranged. In-app notifications always stay on. You can also read everything in the
          portal instead.
        </p>
        {prefsError && <Alert variant="error">{prefsError}</Alert>}
        {prefsSaved && <Alert variant="success">Your message preferences have been saved.</Alert>}
        {!prefs && !prefsError && (
          <p className="mt-4 text-[0.84rem] text-muted">Loading your choices…</p>
        )}
        {prefs && !prefs.sms_available && (
          <div className="mt-4">
            <Alert variant="info">
              Text messages are not switched on yet. To reach the office, call{' '}
              <a className="font-medium underline" href={`tel:${prefs.support_phone}`}>
                {prefs.support_phone}
              </a>
              .
            </Alert>
          </div>
        )}
        {prefs && (
          <div className="mt-5 space-y-3">
            {(
              [
                ['email_enabled', 'Email me', 'Visit notices and reminders by email.'],
                ['sms_enabled', 'Text me', 'Short reminders by SMS to your mobile number.'],
                ['visit_reminders', 'Visit reminders', 'A reminder a day before the visit.'],
                ['appointment_updates', 'Booking updates', 'Requests, confirmations, moves and cancellations.'],
              ] as const
            ).map(([key, title, description]) => (
              <label
                key={key}
                className="flex cursor-pointer items-start gap-3 rounded-2xl border border-forest-900/10 p-4"
              >
                <input
                  type="checkbox"
                  checked={prefs[key]}
                  onChange={(event) =>
                    setPrefs((current) =>
                      current ? { ...current, [key]: event.target.checked } : current,
                    )
                  }
                  className="mt-0.5 h-4 w-4 shrink-0 rounded border-forest-900/25 accent-forest-800"
                />
                <span>
                  <span className="block text-[0.86rem] font-medium text-forest-950">{title}</span>
                  <span className="mt-0.5 block text-[0.78rem] leading-relaxed text-muted">
                    {description}
                  </span>
                </span>
              </label>
            ))}
            <Button type="button" loading={prefsSaving} onClick={() => void savePreferences()}>
              Save preferences
            </Button>
          </div>
        )}
      </section>

      {user.role === 'patient' && (
        <section className="rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.07] sm:p-7">
          <h2 className="font-display text-xl text-forest-950">Care details</h2>
          <p className="mt-1.5 text-[0.86rem] text-muted">
            These details help the nurse prepare for your visit and reach someone if needed.
          </p>
          {careLoading && <p className="mt-4 text-sm text-muted">Loading care details…</p>}
          {care && (
            <form onSubmit={saveCareDetails} className="mt-5 space-y-4">
              {careError && <Alert variant="error">{careError}</Alert>}
              {careSaved && <Alert variant="success">Your care details have been saved.</Alert>}
              <div className="grid gap-4 sm:grid-cols-2">
                <Input
                  label="Date of birth"
                  type="date"
                  value={care.date_of_birth || ''}
                  onChange={(event) =>
                    setCare((current) =>
                      current ? { ...current, date_of_birth: event.target.value || null } : current,
                    )
                  }
                  error={careFields.date_of_birth}
                />
                <div>
                  <label htmlFor="language" className="field-label">Preferred language</label>
                  <select
                    id="language"
                    className="field-input"
                    value={care.preferred_language}
                    onChange={(event) =>
                      setCare((current) =>
                        current ? { ...current, preferred_language: event.target.value } : current,
                      )
                    }
                  >
                    <option>English</option>
                    <option>Kiswahili</option>
                  </select>
                </div>
                <Input
                  label="Emergency contact name"
                  value={care.emergency_contact_name}
                  onChange={(event) =>
                    setCare((current) =>
                      current ? { ...current, emergency_contact_name: event.target.value } : current,
                    )
                  }
                  error={careFields.emergency_contact_name}
                />
                <Input
                  label="Emergency contact phone"
                  type="tel"
                  value={care.emergency_contact_phone}
                  onChange={(event) =>
                    setCare((current) =>
                      current ? { ...current, emergency_contact_phone: event.target.value } : current,
                    )
                  }
                  error={careFields.emergency_contact_phone}
                  hint="Kenyan mobile number."
                />
              </div>
              <Button type="submit" loading={careSaving}>
                Save care details
              </Button>
            </form>
          )}
        </section>
      )}

      <section className="flex flex-col gap-4 rounded-3xl border border-forest-900/10 bg-sage-50/60 p-6 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="font-display text-lg text-forest-950">Sign out</p>
          <p className="mt-1 text-[0.84rem] text-muted">
            You will need your password and second factor to sign in again.
          </p>
        </div>
        <Button type="button" variant="secondary" onClick={() => void logout()}>
          <LogOut className="h-4 w-4" />
          Sign out
        </Button>
      </section>
    </div>
  )
}
