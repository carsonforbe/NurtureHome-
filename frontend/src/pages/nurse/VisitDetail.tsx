import { useEffect, useState, type FormEvent } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import { Alert, Badge, Button, Spinner } from '../../components/ui'
import {
  AlertTriangle,
  ArrowLeft,
  Calendar,
  Check,
  Clock,
  MapPin,
  Phone,
  Shield,
  UserIcon,
} from '../../components/icons'
import { api, ApiError, type VisitDetail as VisitDetailType } from '../../lib/api'
import { formatDate, formatDateTime } from '../../lib/format'
import { visitTone } from './Today'

const observationFields = [
  { kind: 'temperature', label: 'Temperature', unit: '°C', placeholder: '36.8' },
  { kind: 'systolic_bp', label: 'Systolic BP', unit: 'mmHg', placeholder: '120' },
  { kind: 'diastolic_bp', label: 'Diastolic BP', unit: 'mmHg', placeholder: '80' },
  { kind: 'pulse', label: 'Pulse', unit: 'bpm', placeholder: '78' },
  { kind: 'respiration', label: 'Respiratory rate', unit: '/min', placeholder: '16' },
  { kind: 'oxygen_saturation', label: 'Oxygen saturation', unit: '%', placeholder: '98' },
  { kind: 'blood_glucose', label: 'Blood glucose', unit: 'mmol/L', placeholder: '5.4' },
  { kind: 'weight', label: 'Weight', unit: 'kg', placeholder: '68' },
]

export default function NurseVisitDetail() {
  const { user } = useAuth()
  const { reference = '' } = useParams()
  const [visit, setVisit] = useState<VisitDetailType | null>(null)
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [busy, setBusy] = useState('')
  const [summary, setSummary] = useState('')
  const [patientPresent, setPatientPresent] = useState(true)
  const [missedReason, setMissedReason] = useState('')
  const [showMissed, setShowMissed] = useState(false)
  const [consentGranted, setConsentGranted] = useState(true)
  const [consentMethod, setConsentMethod] = useState('verbal')
  const [consentName, setConsentName] = useState('')
  const [consentRelationship, setConsentRelationship] = useState('')
  const [consentNote, setConsentNote] = useState('')
  const [values, setValues] = useState<Record<string, string>>({})
  const [note, setNote] = useState('')

  function applyVisit(next: VisitDetailType) {
    setVisit(next)
    setSummary(next.summary)
    setPatientPresent(next.patient_present ?? true)
    setConsentName((current) => current || next.patient.full_name)
    setConsentRelationship(
      (current) => current || (next.patient.is_self ? 'self' : next.patient.relationship_label),
    )
  }

  useEffect(() => {
    if (user?.role !== 'nurse' || !reference) return
    api
      .nurseVisit(reference)
      .then(applyVisit)
      .catch(() => setError('We could not load this visit. It may not be assigned to you.'))
  }, [user?.role, reference])

  if (!user) return null
  if (user.role !== 'nurse') {
    return (
      <div className="space-y-6">
        <h1 className="font-display text-[2rem] text-forest-950">Visit</h1>
        <Alert variant="info">This workspace is for nurse accounts.</Alert>
      </div>
    )
  }

  if (error) {
    return (
      <div className="space-y-4">
        <Link to="/app/nurse/visits" className="link-quiet inline-flex items-center gap-1.5">
          <ArrowLeft className="h-4 w-4" /> Back to visits
        </Link>
        <Alert variant="error">{error}</Alert>
      </div>
    )
  }

  if (!visit) {
    return (
      <div className="flex items-center gap-3 py-16 text-sm text-muted">
        <Spinner className="h-5 w-5" /> Loading the visit…
      </div>
    )
  }

  const closed = visit.status === 'completed' || visit.status === 'missed'
  const treatmentConsent = visit.consents.find(
    (consent) => consent.kind === 'treatment' && consent.granted,
  )

  async function run(key: string, action: () => Promise<VisitDetailType>) {
    setBusy(key)
    setActionError('')
    try {
      applyVisit(await action())
    } catch (caught) {
      setActionError(
        caught instanceof ApiError ? caught.message : 'The action did not complete. Try again.',
      )
    } finally {
      setBusy('')
    }
  }

  async function advance(status: string) {
    if (status === 'completed') {
      if (summary.trim().length < 20) {
        setActionError('Add a visit summary of at least 20 characters before completing.')
        return
      }
      if (!patientPresent) {
        setActionError('Confirm that the patient was present. If not, record why the visit was missed.')
        return
      }
      if (!treatmentConsent) {
        setActionError('Record the patient’s consent to care before completing the visit.')
        return
      }
      await run('completed', async () => {
        await api.updateNurseVisitNotes(reference, {
          summary: summary.trim(),
          patient_present: patientPresent,
        })
        return api.updateNurseVisitStatus(reference, {
          status: 'completed',
          patient_present: patientPresent,
        })
      })
      return
    }
    await run(status, () =>
      api.updateNurseVisitStatus(reference, {
        status,
        summary: summary.trim() || undefined,
        patient_present: patientPresent,
      }),
    )
  }

  async function recordMissed() {
    if (missedReason.trim().length < 5) {
      setActionError('Give a short reason why the visit was not completed.')
      return
    }
    await run('missed', () =>
      api.updateNurseVisitStatus(reference, {
        status: 'missed',
        missed_reason: missedReason.trim(),
      }),
    )
  }

  async function saveConsent(event: FormEvent) {
    event.preventDefault()
    if (consentName.trim().length < 2) {
      setActionError('Enter the name of the person who gave consent.')
      return
    }
    await run('consent', async () => {
      await api.addNurseConsent(reference, {
        kind: 'treatment',
        granted: consentGranted,
        method: consentMethod,
        granted_by_name: consentName.trim(),
        relationship: consentRelationship.trim(),
        note: consentNote.trim(),
      })
      return api.nurseVisit(reference)
    })
  }

  async function saveObservations(event: FormEvent) {
    event.preventDefault()
    const observations: { kind: string; value?: string; notes?: string }[] = observationFields
      .filter((field) => values[field.kind]?.trim())
      .map((field) => ({ kind: field.kind, value: values[field.kind].trim() }))
    if (note.trim()) observations.push({ kind: 'note', notes: note.trim() })
    if (observations.length === 0) {
      setActionError('Enter at least one observation or a clinical note.')
      return
    }
    await run('observations', async () => {
      await api.addNurseObservations(reference, observations)
      setValues({})
      setNote('')
      return api.nurseVisit(reference)
    })
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Link to="/app/nurse/visits" className="link-quiet inline-flex items-center gap-1.5">
          <ArrowLeft className="h-4 w-4" /> Back to visits
        </Link>
        <span className="font-mono text-[0.72rem] text-muted">{visit.appointment.reference}</span>
      </div>

      <header className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={visitTone(visit.status)}>{visit.status_label}</Badge>
            <span className="text-[0.75rem] text-muted">{visit.appointment.status_label}</span>
          </div>
          <h1 className="mt-2 font-display text-[2.1rem] leading-[1.08] tracking-[-0.02em] text-forest-950 sm:text-[2.5rem]">
            {visit.patient.full_name}
          </h1>
          <p className="mt-1 text-[0.9rem] text-muted">
            {visit.appointment.service_name} · {visit.appointment.duration_minutes} min
          </p>
        </div>
        <div className="rounded-2xl bg-white px-4 py-3 text-[0.8rem] text-forest-900 ring-1 ring-forest-950/[0.07]">
          <p className="flex items-center gap-2">
            <Calendar className="h-4 w-4 text-forest-600" />
            {formatDate(visit.appointment.scheduled_date)}
          </p>
          <p className="mt-1 flex items-center gap-2">
            <Clock className="h-4 w-4 text-forest-600" />
            {visit.appointment.time_window_label}
          </p>
        </div>
      </header>

      {actionError && <Alert variant="error">{actionError}</Alert>}

      <div className="grid gap-5 lg:grid-cols-[1.15fr_0.85fr] lg:items-start">
        <div className="min-w-0 space-y-5">
          <section className="rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.07]">
            <div className="flex items-center gap-2">
              <UserIcon className="h-4 w-4 text-forest-700" />
              <h2 className="font-display text-xl text-forest-950">Authorised patient summary</h2>
            </div>
            <dl className="mt-4 grid gap-3 text-[0.84rem] sm:grid-cols-2">
              <div>
                <dt className="text-[0.68rem] uppercase tracking-[0.12em] text-muted">Patient</dt>
                <dd className="mt-0.5 font-medium text-forest-950">{visit.patient.full_name}</dd>
              </div>
              <div>
                <dt className="text-[0.68rem] uppercase tracking-[0.12em] text-muted">Age</dt>
                <dd className="mt-0.5 text-forest-950">
                  {visit.patient.age !== null ? `${visit.patient.age} years` : 'Not recorded'}
                </dd>
              </div>
              <div>
                <dt className="text-[0.68rem] uppercase tracking-[0.12em] text-muted">Relationship</dt>
                <dd className="mt-0.5 text-forest-950">{visit.patient.relationship_label}</dd>
              </div>
              <div>
                <dt className="text-[0.68rem] uppercase tracking-[0.12em] text-muted">Patient phone</dt>
                <dd className="mt-0.5 text-forest-950">
                  {visit.patient.phone ? (
                    <a className="inline-flex items-center gap-1.5 text-forest-800" href={`tel:${visit.patient.phone}`}>
                      <Phone className="h-3.5 w-3.5" /> {visit.patient.phone}
                    </a>
                  ) : (
                    'Not recorded'
                  )}
                </dd>
              </div>
              <div>
                <dt className="text-[0.68rem] uppercase tracking-[0.12em] text-muted">Requested by</dt>
                <dd className="mt-0.5 text-forest-950">{visit.appointment.requested_by}</dd>
              </div>
              <div>
                <dt className="text-[0.68rem] uppercase tracking-[0.12em] text-muted">Authorisation</dt>
                <dd className="mt-0.5 text-forest-950">
                  {visit.patient.authorisation_confirmed ? 'Recorded' : 'Self'}
                </dd>
              </div>
            </dl>
            <div className="mt-4 rounded-2xl bg-sage-50/80 p-4 text-[0.82rem] leading-relaxed text-forest-900/85">
              <p className="flex items-start gap-2">
                <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-forest-600" />
                <span>
                  {visit.appointment.address_line1}
                  {visit.appointment.address_line2 ? `, ${visit.appointment.address_line2}` : ''} ·{' '}
                  {visit.appointment.area_name}
                </span>
              </p>
              {visit.appointment.address_instructions && (
                <p className="mt-2 pl-6 text-muted">{visit.appointment.address_instructions}</p>
              )}
              {visit.appointment.navigation_url && (
                <a
                  className="mt-2 inline-flex items-center gap-1.5 pl-6 text-[0.8rem] font-medium text-forest-800 underline-offset-2 hover:underline"
                  href={visit.appointment.navigation_url}
                  target="_blank"
                  rel="noreferrer noopener"
                >
                  <MapPin className="h-3.5 w-3.5" /> Open directions in Maps
                </a>
              )}
              <p className="mt-2 flex items-start gap-2">
                <Phone className="mt-0.5 h-4 w-4 shrink-0 text-forest-600" />
                <a href={`tel:${visit.appointment.contact_phone}`}>{visit.appointment.contact_phone}</a>
              </p>
            </div>
            {visit.appointment.patient_notes && (
              <div className="mt-3 rounded-2xl border border-forest-900/10 px-4 py-3 text-[0.82rem] leading-relaxed text-forest-900/85">
                <p className="text-[0.68rem] font-semibold uppercase tracking-[0.12em] text-muted">
                  Notes from the request
                </p>
                <p className="mt-1">{visit.appointment.patient_notes}</p>
              </div>
            )}
            <p className="mt-3 flex items-start gap-2 text-[0.72rem] leading-relaxed text-muted">
              <Shield className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              Shared under booking consent {visit.appointment.booking_consent_version}. Do not copy
              or discuss these details outside care delivery.
            </p>
          </section>

          <section className="rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.07]">
            <h2 className="font-display text-xl text-forest-950">Visit record</h2>
            <p className="mt-1 text-[0.82rem] text-muted">
              Record what happened. The record closes after completion and cannot be edited.
            </p>
            {closed ? (
              <div className="mt-4 space-y-3">
                {visit.status === 'missed' ? (
                  <Alert variant="warning">
                    Visit not completed: {visit.missed_reason || 'No reason recorded.'}
                  </Alert>
                ) : (
                  <div className="rounded-2xl bg-sage-50/80 p-4 text-[0.84rem] leading-relaxed text-forest-900/85">
                    <p className="text-[0.68rem] font-semibold uppercase tracking-[0.12em] text-muted">
                      Summary
                    </p>
                    <p className="mt-1 whitespace-pre-line">{visit.summary}</p>
                  </div>
                )}
                <p className="text-[0.74rem] text-muted">
                  {visit.completed_at
                    ? `Closed ${formatDateTime(visit.completed_at)}`
                    : 'This visit is closed.'}
                </p>
              </div>
            ) : (
              <>
                <div className="mt-4">
                  <label htmlFor="summary" className="field-label">
                    Visit summary
                  </label>
                  <textarea
                    id="summary"
                    className="field-input min-h-[120px] resize-y"
                    maxLength={4000}
                    value={summary}
                    onChange={(event) => setSummary(event.target.value)}
                    placeholder="What did you assess, do and advise? Include any escalation or follow-up."
                  />
                  <p className="mt-1 text-[0.72rem] text-muted">
                    At least 20 characters are needed to complete the visit.
                  </p>
                </div>
                <label className="mt-4 flex cursor-pointer items-start gap-2.5 text-[0.82rem] text-forest-950/85">
                  <input
                    type="checkbox"
                    checked={patientPresent}
                    onChange={(event) => setPatientPresent(event.target.checked)}
                    className="mt-0.5 h-4 w-4 shrink-0 rounded border-forest-900/25 accent-forest-800"
                  />
                  <span>The patient was present for this visit.</span>
                </label>

                <div className="mt-5 flex flex-wrap gap-2">
                  {visit.status === 'scheduled' && (
                    <Button
                      type="button"
                      variant="secondary"
                      size="sm"
                      loading={busy === 'en_route'}
                      onClick={() => void advance('en_route')}
                    >
                      On my way
                    </Button>
                  )}
                  {(visit.status === 'scheduled' || visit.status === 'en_route') && (
                    <Button
                      type="button"
                      size="sm"
                      loading={busy === 'in_progress'}
                      onClick={() => void advance('in_progress')}
                    >
                      Start visit
                    </Button>
                  )}
                  {visit.status === 'in_progress' && (
                    <Button
                      type="button"
                      size="sm"
                      loading={busy === 'completed'}
                      onClick={() => void advance('completed')}
                    >
                      <Check className="h-4 w-4" /> Complete visit
                    </Button>
                  )}
                  <Button
                    type="button"
                    variant="ghost"
                    size="sm"
                    onClick={() => setShowMissed((current) => !current)}
                  >
                    Could not complete
                  </Button>
                </div>
                {showMissed && (
                  <div className="mt-3 rounded-2xl border border-amber-200 bg-amber-50/70 p-3">
                    <label htmlFor="missed" className="field-label">
                      Why was the visit not completed?
                    </label>
                    <input
                      id="missed"
                      className="field-input mt-1 bg-white py-2 text-[0.84rem]"
                      value={missedReason}
                      onChange={(event) => setMissedReason(event.target.value)}
                      maxLength={300}
                      placeholder="For example: patient admitted to hospital"
                    />
                    <Button
                      type="button"
                      variant="danger"
                      size="sm"
                      className="mt-2"
                      loading={busy === 'missed'}
                      onClick={() => void recordMissed()}
                    >
                      Close as not completed
                    </Button>
                  </div>
                )}
              </>
            )}
          </section>

          <section className="rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.07]">
            <h2 className="font-display text-xl text-forest-950">Clinical observations</h2>
            <p className="mt-1 text-[0.82rem] text-muted">
              Values outside a plausible range are rejected. This record does not replace clinical
              judgement.
            </p>

            {visit.observations.length > 0 && (
              <div className="mt-4 divide-y divide-forest-900/[0.07] rounded-2xl bg-sage-50/60 px-4">
                {visit.observations.map((observation) => (
                  <div
                    key={observation.id}
                    className="flex flex-wrap items-center justify-between gap-2 py-2.5 text-[0.82rem]"
                  >
                    <span className="text-muted">{observation.kind_label}</span>
                    <span className="font-medium text-forest-950">
                      {observation.value !== null ? `${observation.value} ${observation.unit}` : ''}
                      {observation.notes ? ` ${observation.notes}` : ''}
                    </span>
                  </div>
                ))}
              </div>
            )}

            {!closed && (
              <form onSubmit={saveObservations} className="mt-4 space-y-4">
                <div className="grid gap-3 sm:grid-cols-2">
                  {observationFields.map((field) => (
                    <div key={field.kind}>
                      <label htmlFor={field.kind} className="field-label">
                        {field.label} <span className="font-normal text-muted">({field.unit})</span>
                      </label>
                      <input
                        id={field.kind}
                        inputMode="decimal"
                        className="field-input py-2 text-[0.86rem]"
                        placeholder={field.placeholder}
                        value={values[field.kind] || ''}
                        onChange={(event) =>
                          setValues((current) => ({ ...current, [field.kind]: event.target.value }))
                        }
                      />
                    </div>
                  ))}
                </div>
                <div>
                  <label htmlFor="clinical-note" className="field-label">
                    Clinical note
                  </label>
                  <textarea
                    id="clinical-note"
                    className="field-input min-h-[80px] resize-y"
                    maxLength={1000}
                    value={note}
                    onChange={(event) => setNote(event.target.value)}
                    placeholder="Wound appearance, medication given, advice, escalation."
                  />
                </div>
                <Button type="submit" variant="secondary" size="sm" loading={busy === 'observations'}>
                  Add observations
                </Button>
              </form>
            )}
          </section>
        </div>

        <aside className="min-w-0 space-y-5">
          <section className="rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.07]">
            <h2 className="font-display text-xl text-forest-950">Consent</h2>
            <p className="mt-1 text-[0.82rem] leading-relaxed text-muted">
              Record consent before care. Completion is blocked without a granted consent to care.
            </p>

            {visit.consents.length > 0 && (
              <div className="mt-4 space-y-2">
                {visit.consents.map((consent) => (
                  <div key={consent.id} className="rounded-xl bg-sage-50/80 px-3 py-2.5 text-[0.78rem]">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-medium text-forest-950">{consent.kind_label}</span>
                      <Badge tone={consent.granted ? 'sage' : 'muted'}>
                        {consent.granted ? 'Granted' : 'Refused'}
                      </Badge>
                    </div>
                    <p className="mt-1 text-muted">
                      {consent.method_label} · {consent.granted_by_name}
                      {consent.relationship ? ` (${consent.relationship})` : ''} ·{' '}
                      {formatDateTime(consent.captured_at)}
                    </p>
                    {consent.note && <p className="mt-1 text-forest-900/75">{consent.note}</p>}
                  </div>
                ))}
              </div>
            )}

            {!closed && !visit.consents.some((consent) => consent.kind === 'treatment') && (
              <form onSubmit={saveConsent} className="mt-4 space-y-3">
                <div>
                  <label htmlFor="consent-name" className="field-label">
                    Consent given by
                  </label>
                  <input
                    id="consent-name"
                    className="field-input py-2 text-[0.86rem]"
                    value={consentName}
                    onChange={(event) => setConsentName(event.target.value)}
                    required
                  />
                </div>
                <div className="grid gap-3 sm:grid-cols-2">
                  <div>
                    <label htmlFor="consent-relationship" className="field-label">
                      Relationship
                    </label>
                    <input
                      id="consent-relationship"
                      className="field-input py-2 text-[0.86rem]"
                      value={consentRelationship}
                      onChange={(event) => setConsentRelationship(event.target.value)}
                    />
                  </div>
                  <div>
                    <label htmlFor="consent-method" className="field-label">
                      Method
                    </label>
                    <select
                      id="consent-method"
                      className="field-input py-2 text-[0.86rem]"
                      value={consentMethod}
                      onChange={(event) => setConsentMethod(event.target.value)}
                    >
                      <option value="verbal">Verbal</option>
                      <option value="written">Written</option>
                    </select>
                  </div>
                </div>
                <label className="flex cursor-pointer items-start gap-2.5 text-[0.8rem] text-forest-950/85">
                  <input
                    type="checkbox"
                    checked={consentGranted}
                    onChange={(event) => setConsentGranted(event.target.checked)}
                    className="mt-0.5 h-4 w-4 shrink-0 rounded border-forest-900/25 accent-forest-800"
                  />
                  <span>Consent to care was granted.</span>
                </label>
                <div>
                  <label htmlFor="consent-note" className="field-label">
                    Note (optional)
                  </label>
                  <input
                    id="consent-note"
                    className="field-input py-2 text-[0.86rem]"
                    value={consentNote}
                    onChange={(event) => setConsentNote(event.target.value)}
                    maxLength={500}
                  />
                </div>
                <Button type="submit" size="sm" loading={busy === 'consent'}>
                  Record consent
                </Button>
              </form>
            )}

            {!closed && treatmentConsent && (
              <p className="mt-3 flex items-start gap-2 rounded-xl bg-sage-50 px-3 py-2 text-[0.76rem] text-forest-900/80">
                <Check className="mt-0.5 h-3.5 w-3.5 shrink-0 text-forest-700" />
                Consent to care is recorded. You can complete the visit when the summary is ready.
              </p>
            )}
          </section>

          <div className="rounded-2xl border border-amber-200 bg-amber-50/70 p-4">
            <div className="flex gap-3">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-800" />
              <p className="text-[0.76rem] leading-relaxed text-amber-900/80">
                This is planned home care, not emergency care. For chest pain, breathing difficulty,
                severe bleeding or a sick newborn, call <strong>999</strong> or <strong>112</strong>.
              </p>
            </div>
          </div>
        </aside>
      </div>
    </div>
  )
}
