import { useEffect, useState, type FormEvent } from 'react'
import { useAuth } from '../../context/AuthContext'
import { Alert, Badge, Button, EmptyState, Input, Spinner } from '../../components/ui'
import { Check, HeartPulse, UserIcon } from '../../components/icons'
import { api, ApiError, type CareRecipient } from '../../lib/api'

const relationships = [
  { value: 'spouse', label: 'Spouse or partner' },
  { value: 'parent', label: 'Parent' },
  { value: 'child', label: 'Child' },
  { value: 'sibling', label: 'Sibling' },
  { value: 'guardian', label: 'Legal guardian' },
  { value: 'other', label: 'Other authorised person' },
]

export default function CareCircle() {
  const { user } = useAuth()
  const [recipients, setRecipients] = useState<CareRecipient[] | null>(null)
  const [error, setError] = useState('')
  const [showForm, setShowForm] = useState(false)
  const [form, setForm] = useState({
    full_name: '',
    relationship: 'parent',
    date_of_birth: '',
    phone: '',
    authorisation_note: '',
  })
  const [consent, setConsent] = useState(false)
  const [fields, setFields] = useState<Record<string, string>>({})
  const [formError, setFormError] = useState('')
  const [saving, setSaving] = useState(false)
  const [removeId, setRemoveId] = useState<string | null>(null)
  const [removeError, setRemoveError] = useState('')

  async function load() {
    setError('')
    try {
      setRecipients(await api.recipients())
    } catch {
      setError('We could not load your care circle. Refresh the page to try again.')
    }
  }

  useEffect(() => {
    if (user?.role === 'patient') void load()
  }, [user?.role])

  if (!user) return null
  if (user.role !== 'patient') {
    return (
      <div className="space-y-6">
        <h1 className="font-display text-[2rem] text-forest-950">Care circle</h1>
        <Alert variant="info">Care recipients belong to patient accounts.</Alert>
      </div>
    )
  }

  function update(key: keyof typeof form, value: string) {
    setForm((current) => ({ ...current, [key]: value }))
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setFormError('')
    setFields({})
    if (!consent) {
      setFormError('Confirm that you have this person’s permission to arrange care.')
      return
    }
    setSaving(true)
    try {
      const created = await api.createRecipient({
        full_name: form.full_name.trim(),
        relationship: form.relationship,
        date_of_birth: form.date_of_birth || undefined,
        phone: form.phone.trim() || undefined,
        authorisation_note: form.authorisation_note.trim(),
        consent_to_care: consent,
      })
      setRecipients((current) => [...(current || []), created])
      setForm({
        full_name: '',
        relationship: 'parent',
        date_of_birth: '',
        phone: '',
        authorisation_note: '',
      })
      setConsent(false)
      setShowForm(false)
    } catch (caught) {
      if (caught instanceof ApiError) {
        setFormError(caught.message)
        setFields(caught.fields)
      } else {
        setFormError('Could not add this person. Check your connection and try again.')
      }
    } finally {
      setSaving(false)
    }
  }

  async function remove(id: string) {
    setRemoveError('')
    try {
      await api.deleteRecipient(id)
      setRecipients((current) => (current || []).filter((item) => item.id !== id))
      setRemoveId(null)
    } catch (caught) {
      setRemoveError(
        caught instanceof ApiError ? caught.message : 'Could not remove this person.',
      )
    }
  }

  return (
    <div className="space-y-7">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">Family and consent</p>
          <h1 className="mt-2 font-display text-[2.1rem] leading-[1.08] tracking-[-0.02em] text-forest-950 sm:text-[2.5rem]">
            Your care circle
          </h1>
          <p className="mt-2 max-w-2xl text-[0.92rem] leading-relaxed text-muted">
            Book visits for yourself or for someone you are authorised to care for. Every family
            record needs a clear authorisation.
          </p>
        </div>
        <Button type="button" onClick={() => setShowForm((value) => !value)}>
          {showForm ? 'Close form' : 'Add a person'}
        </Button>
      </header>

      {error && <Alert variant="error">{error}</Alert>}

      {showForm && (
        <form
          onSubmit={handleSubmit}
          className="space-y-4 rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.07] sm:p-7"
        >
          <div>
            <h2 className="font-display text-xl text-forest-950">Add someone you care for</h2>
            <p className="mt-1 text-[0.84rem] leading-relaxed text-muted">
              Add a parent, child, partner or someone you are legally authorised to represent.
              They can ask to withdraw this authorisation at any time.
            </p>
          </div>
          {formError && <Alert variant="error">{formError}</Alert>}
          <div className="grid gap-4 sm:grid-cols-2">
            <Input
              label="Full name"
              value={form.full_name}
              onChange={(event) => update('full_name', event.target.value)}
              error={fields.full_name}
              autoComplete="off"
              required
            />
            <div>
              <label htmlFor="relationship" className="field-label">Relationship to you</label>
              <select
                id="relationship"
                className="field-input"
                value={form.relationship}
                onChange={(event) => update('relationship', event.target.value)}
              >
                {relationships.map((item) => (
                  <option key={item.value} value={item.value}>{item.label}</option>
                ))}
              </select>
              {fields.relationship && (
                <p className="mt-1.5 text-[0.8rem] text-red-700">{fields.relationship}</p>
              )}
            </div>
            <Input
              label="Date of birth"
              type="date"
              value={form.date_of_birth}
              onChange={(event) => update('date_of_birth', event.target.value)}
              error={fields.date_of_birth}
            />
            <Input
              label="Mobile number (optional)"
              type="tel"
              value={form.phone}
              onChange={(event) => update('phone', event.target.value)}
              error={fields.phone}
              hint="Used to coordinate the visit."
            />
          </div>
          <div>
            <label htmlFor="authorisation_note" className="field-label">
              How are you authorised to arrange their care?
            </label>
            <textarea
              id="authorisation_note"
              className="field-input min-h-[90px] resize-y"
              value={form.authorisation_note}
              onChange={(event) => update('authorisation_note', event.target.value)}
              placeholder="For example: I am her daughter and I manage her care and appointments."
              maxLength={300}
              required
            />
            {fields.authorisation_note && (
              <p className="mt-1.5 text-[0.8rem] text-red-700">{fields.authorisation_note}</p>
            )}
          </div>
          <label className="flex cursor-pointer items-start gap-2.5 rounded-2xl bg-sage-50 px-4 py-3 text-[0.82rem] leading-relaxed text-forest-950/85">
            <input
              type="checkbox"
              checked={consent}
              onChange={(event) => setConsent(event.target.checked)}
              className="mt-0.5 h-4 w-4 shrink-0 rounded border-forest-900/25 accent-forest-800"
            />
            <span>
              I confirm that this person has given permission, or that I have lawful authority to
              arrange care for them. I understand this authorisation is recorded in the audit trail.
            </span>
          </label>
          {fields.consent_to_care && (
            <p className="text-[0.8rem] text-red-700">{fields.consent_to_care}</p>
          )}
          <Button type="submit" loading={saving}>
            Add to care circle
          </Button>
        </form>
      )}

      {!recipients && !error && (
        <div className="flex items-center gap-3 py-8 text-sm text-muted">
          <Spinner className="h-5 w-5" /> Loading your care circle…
        </div>
      )}

      {recipients && recipients.length === 0 && (
        <EmptyState
          title="No care recipients yet"
          description="Add yourself or someone you care for to request a home visit."
        />
      )}

      <div className="grid gap-4 sm:grid-cols-2">
        {recipients?.map((recipient) => (
          <article
            key={recipient.id}
            className="rounded-3xl bg-white p-5 ring-1 ring-forest-950/[0.07]"
          >
            <div className="flex items-start justify-between gap-3">
              <span className="grid h-11 w-11 place-items-center rounded-full bg-sage-100 text-forest-700">
                {recipient.is_self ? <UserIcon className="h-5 w-5" /> : <HeartPulse className="h-5 w-5" />}
              </span>
              <Badge tone={recipient.is_self ? 'sage' : 'gold'}>
                {recipient.is_self ? 'You' : 'Authorised'}
              </Badge>
            </div>
            <h2 className="mt-3 font-display text-xl text-forest-950">{recipient.full_name}</h2>
            <p className="text-[0.8rem] text-muted">
              {recipient.is_self ? 'Your own care record' : recipient.relationship_label}
              {recipient.date_of_birth
                ? ` · Born ${new Date(`${recipient.date_of_birth}T00:00:00`).toLocaleDateString('en-GB')}`
                : ''}
            </p>
            {!recipient.is_self && (
              <div className="mt-3 rounded-xl bg-sage-50/80 px-3 py-2.5 text-[0.76rem] leading-relaxed text-forest-900/75">
                <p className="flex items-start gap-1.5">
                  <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-forest-600" />
                  Authorisation recorded{' '}
                  {recipient.authorisation_confirmed_at
                    ? new Date(recipient.authorisation_confirmed_at).toLocaleDateString('en-GB')
                    : ''}
                </p>
                {recipient.authorisation_note && (
                  <p className="mt-1 text-muted">“{recipient.authorisation_note}”</p>
                )}
              </div>
            )}
            <div className="mt-4 flex items-center justify-between gap-2 border-t border-forest-900/[0.07] pt-3">
              <a
                href={`/app/book`}
                className="text-[0.8rem] font-medium text-forest-800 hover:text-forest-950"
              >
                Book a visit
              </a>
              {!recipient.is_self && (
                <button
                  type="button"
                  className="text-[0.76rem] text-muted underline decoration-forest-300 underline-offset-2 hover:text-red-700"
                  onClick={() => setRemoveId(recipient.id)}
                >
                  Remove
                </button>
              )}
            </div>
            {removeId === recipient.id && (
              <div className="mt-3 rounded-xl border border-red-100 bg-red-50/60 p-3">
                <p className="text-[0.78rem] text-red-900">
                  Remove {recipient.full_name}? Past appointments stay in your history.
                </p>
                {removeError && <p className="mt-1 text-[0.75rem] text-red-700">{removeError}</p>}
                <div className="mt-2 flex gap-2">
                  <Button
                    type="button"
                    variant="danger"
                    size="sm"
                    onClick={() => void remove(recipient.id)}
                  >
                    Remove
                  </Button>
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => {
                      setRemoveId(null)
                      setRemoveError('')
                    }}
                  >
                    Keep
                  </Button>
                </div>
              </div>
            )}
          </article>
        ))}
      </div>

      <p className="rounded-2xl border border-forest-900/10 bg-sage-50/60 p-4 text-[0.78rem] leading-relaxed text-muted">
        If someone you added asks to withdraw their permission, contact our care team. Their record
        will be restricted from new bookings, and existing clinical records are retained as required
        by law.
      </p>
    </div>
  )
}
