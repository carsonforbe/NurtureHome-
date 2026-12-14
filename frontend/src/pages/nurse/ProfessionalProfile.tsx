import { useEffect, useRef, useState, type FormEvent } from 'react'
import { useAuth } from '../../context/AuthContext'
import { Alert, Badge, Button, Spinner } from '../../components/ui'
import { Check, Shield, UserIcon } from '../../components/icons'
import {
  api,
  ApiError,
  type NurseCredential,
  type NurseDocumentMeta,
  type NurseProfile,
} from '../../lib/api'
import { formatDate } from '../../lib/format'

const credentialKinds = [
  { value: 'nursing_license', label: 'Nursing council licence' },
  { value: 'national_id', label: 'National identity document' },
  { value: 'police_clearance', label: 'Police clearance' },
  { value: 'professional_indemnity', label: 'Professional indemnity' },
  { value: 'other', label: 'Other credential' },
]

function credentialTone(status: string): 'sage' | 'gold' | 'muted' {
  if (status === 'verified') return 'sage'
  if (status === 'pending') return 'gold'
  return 'muted'
}

export default function NurseProfessionalProfile() {
  const { user } = useAuth()
  const [profile, setProfile] = useState<NurseProfile | null>(null)
  const [credentials, setCredentials] = useState<NurseCredential[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [saving, setSaving] = useState(false)
  const [saved, setSaved] = useState(false)
  const [fields, setFields] = useState<Record<string, string>>({})
  const [form, setForm] = useState({
    registration_number: '',
    license_expiry: '',
    qualifications: '',
    specialities: '',
    years_experience: '',
    bio: '',
    is_accepting_visits: false,
  })
  const [credential, setCredential] = useState({
    kind: 'nursing_license',
    title: '',
    reference_number: '',
    issuer: '',
    issued_on: '',
    expires_on: '',
  })
  const [credentialError, setCredentialError] = useState('')
  const [credentialSaving, setCredentialSaving] = useState(false)

  const [documents, setDocuments] = useState<NurseDocumentMeta[]>([])
  const [documentError, setDocumentError] = useState('')
  const [documentBusy, setDocumentBusy] = useState('')
  const fileInput = useRef<HTMLInputElement | null>(null)

  function applyProfile(next: NurseProfile) {
    setProfile(next)
    setForm({
      registration_number: next.registration_number,
      license_expiry: next.license_expiry || '',
      qualifications: next.qualifications,
      specialities: next.specialities,
      years_experience: next.years_experience ? String(next.years_experience) : '',
      bio: next.bio,
      is_accepting_visits: next.is_accepting_visits,
    })
  }

  useEffect(() => {
    if (user?.role !== 'nurse') {
      setLoading(false)
      return
    }
    Promise.all([api.nurseProfile(), api.nurseCredentials(), api.nurseDocuments()])
      .then(([nextProfile, nextCredentials, nextDocuments]) => {
        applyProfile(nextProfile)
        setCredentials(nextCredentials)
        setDocuments(nextDocuments)
      })
      .catch(() => setError('We could not load your professional record. Refresh the page.'))
      .finally(() => setLoading(false))
  }, [user?.role])

  if (!user) return null
  if (user.role !== 'nurse') {
    return (
      <div className="space-y-6">
        <h1 className="font-display text-[2rem] text-forest-950">Professional profile</h1>
        <Alert variant="info">This workspace is for nurse accounts.</Alert>
      </div>
    )
  }

  async function saveProfile(event: FormEvent) {
    event.preventDefault()
    setError('')
    setFields({})
    setSaved(false)
    setSaving(true)
    try {
      const updated = await api.updateNurseProfile({
        registration_number: form.registration_number.trim(),
        license_expiry: form.license_expiry || null,
        qualifications: form.qualifications.trim(),
        specialities: form.specialities.trim(),
        years_experience: form.years_experience ? Number(form.years_experience) : null,
        bio: form.bio.trim(),
        is_accepting_visits: form.is_accepting_visits,
      })
      applyProfile(updated)
      setSaved(true)
    } catch (caught) {
      if (caught instanceof ApiError) {
        setError(caught.message)
        setFields(caught.fields)
      } else {
        setError('Could not save your profile. Try again.')
      }
    } finally {
      setSaving(false)
    }
  }

  async function addCredential(event: FormEvent) {
    event.preventDefault()
    setCredentialError('')
    setCredentialSaving(true)
    try {
      const created = await api.createNurseCredential({
        kind: credential.kind,
        title: credential.title.trim(),
        reference_number: credential.reference_number.trim(),
        issuer: credential.issuer.trim(),
        issued_on: credential.issued_on || undefined,
        expires_on: credential.expires_on || undefined,
      })
      setCredentials((current) => [created, ...current])
      setCredential({
        kind: 'nursing_license',
        title: '',
        reference_number: '',
        issuer: '',
        issued_on: '',
        expires_on: '',
      })
    } catch (caught) {
      setCredentialError(caught instanceof ApiError ? caught.message : 'Could not add the credential.')
    } finally {
      setCredentialSaving(false)
    }
  }

  async function uploadDocument(file: File) {
    setDocumentError('')
    setDocumentBusy('upload')
    try {
      const created = await api.uploadNurseDocument(file)
      setDocuments((current) => [created, ...current])
    } catch (caught) {
      setDocumentError(
        caught instanceof ApiError ? caught.message : 'Could not upload this file. Try again.',
      )
    } finally {
      setDocumentBusy('')
      if (fileInput.current) fileInput.current.value = ''
    }
  }

  async function downloadDocument(document: NurseDocumentMeta) {
    setDocumentError('')
    setDocumentBusy(document.id)
    try {
      await api.downloadNurseDocument(document.id)
    } catch (caught) {
      setDocumentError(
        caught instanceof ApiError ? caught.message : 'Could not download this file.',
      )
    } finally {
      setDocumentBusy('')
    }
  }

  async function removeDocument(document: NurseDocumentMeta) {
    setDocumentError('')
    setDocumentBusy(document.id)
    try {
      await api.deleteNurseDocument(document.id)
      setDocuments((current) => current.filter((item) => item.id !== document.id))
    } catch (caught) {
      setDocumentError(
        caught instanceof ApiError ? caught.message : 'Could not remove this file.',
      )
    } finally {
      setDocumentBusy('')
    }
  }

  async function removeCredential(id: string) {
    setCredentialError('')
    try {
      await api.deleteNurseCredential(id)
      setCredentials((current) => current.filter((item) => item.id !== id))
    } catch (caught) {
      setCredentialError(caught instanceof ApiError ? caught.message : 'Could not remove the credential.')
    }
  }

  if (loading) {
    return (
      <div className="flex items-center gap-3 py-16 text-sm text-muted">
        <Spinner className="h-5 w-5" /> Loading your professional record…
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <header>
        <p className="eyebrow">Professional record</p>
        <h1 className="mt-2 font-display text-[2.1rem] leading-[1.08] tracking-[-0.02em] text-forest-950 sm:text-[2.5rem]">
          Professional profile
        </h1>
        <p className="mt-2 max-w-2xl text-[0.92rem] leading-relaxed text-muted">
          Your registration, credentials and clinical specialities. An administrator verifies these
          details before visits are assigned.
        </p>
      </header>

      {profile && (
        <div
          className={`rounded-3xl p-5 ring-1 ${
            profile.is_assignable
              ? 'bg-sage-50 ring-sage-300/70'
              : 'bg-amber-50/70 ring-amber-200'
          }`}
        >
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="flex items-start gap-3">
              <span className="grid h-10 w-10 place-items-center rounded-full bg-white text-forest-700 ring-1 ring-forest-900/10">
                {profile.is_assignable ? <Check className="h-5 w-5" /> : <Shield className="h-5 w-5" />}
              </span>
              <div>
                <p className="text-[0.9rem] font-semibold text-forest-950">
                  {profile.is_assignable ? 'Ready for assignments' : 'Not ready for assignments'}
                </p>
                <p className="mt-1 text-[0.8rem] leading-relaxed text-forest-900/75">
                  {profile.is_assignable
                    ? 'Your profile, licence and second factor are current.'
                    : profile.assignability_reason}
                </p>
              </div>
            </div>
            <Badge tone={profile.verified ? 'sage' : 'gold'}>
              {profile.verified ? 'Profile verified' : 'Verification pending'}
            </Badge>
          </div>
        </div>
      )}

      <section className="rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.07]">
        <div className="flex items-center gap-2">
          <UserIcon className="h-4 w-4 text-forest-700" />
          <h2 className="font-display text-xl text-forest-950">Details</h2>
        </div>
        {error && <Alert variant="error" className="mt-4">{error}</Alert>}
        {saved && <Alert variant="success" className="mt-4">Professional profile saved.</Alert>}
        <form onSubmit={saveProfile} className="mt-4 space-y-4">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="registration" className="field-label">Nursing registration number</label>
              <input
                id="registration"
                className="field-input"
                value={form.registration_number}
                onChange={(event) => setForm((current) => ({ ...current, registration_number: event.target.value }))}
                maxLength={64}
              />
              {fields.registration_number && <p className="mt-1 text-[0.8rem] text-red-700">{fields.registration_number}</p>}
            </div>
            <div>
              <label htmlFor="license-expiry" className="field-label">Licence expiry</label>
              <input
                id="license-expiry"
                type="date"
                className="field-input"
                value={form.license_expiry}
                onChange={(event) => setForm((current) => ({ ...current, license_expiry: event.target.value }))}
              />
              {fields.license_expiry && <p className="mt-1 text-[0.8rem] text-red-700">{fields.license_expiry}</p>}
            </div>
            <div>
              <label htmlFor="specialities" className="field-label">Specialities</label>
              <input
                id="specialities"
                className="field-input"
                value={form.specialities}
                onChange={(event) => setForm((current) => ({ ...current, specialities: event.target.value }))}
                placeholder="Wound care, maternal health"
                maxLength={240}
              />
            </div>
            <div>
              <label htmlFor="years" className="field-label">Years of experience</label>
              <input
                id="years"
                type="number"
                min={0}
                max={60}
                className="field-input"
                value={form.years_experience}
                onChange={(event) => setForm((current) => ({ ...current, years_experience: event.target.value }))}
              />
              {fields.years_experience && <p className="mt-1 text-[0.8rem] text-red-700">{fields.years_experience}</p>}
            </div>
          </div>
          <div>
            <label htmlFor="qualifications" className="field-label">Qualifications</label>
            <textarea
              id="qualifications"
              className="field-input min-h-[80px] resize-y"
              value={form.qualifications}
              onChange={(event) => setForm((current) => ({ ...current, qualifications: event.target.value }))}
              maxLength={2000}
              placeholder="Diploma in Nursing, Kenya Medical Training College"
            />
          </div>
          <div>
            <label htmlFor="bio" className="field-label">Short professional biography</label>
            <textarea
              id="bio"
              className="field-input min-h-[90px] resize-y"
              value={form.bio}
              onChange={(event) => setForm((current) => ({ ...current, bio: event.target.value }))}
              maxLength={1000}
              placeholder="Your experience and the care you provide."
            />
          </div>
          <label className="flex cursor-pointer items-start gap-2.5 rounded-2xl bg-sage-50 px-4 py-3 text-[0.82rem] leading-relaxed text-forest-950/85">
            <input
              type="checkbox"
              checked={form.is_accepting_visits}
              onChange={(event) => setForm((current) => ({ ...current, is_accepting_visits: event.target.checked }))}
              className="mt-0.5 h-4 w-4 shrink-0 rounded border-forest-900/25 accent-forest-800"
            />
            <span>I am accepting new home visits.</span>
          </label>
          <Button type="submit" loading={saving}>Save professional profile</Button>
        </form>
      </section>

      <section className="rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.07]">
        <h2 className="font-display text-xl text-forest-950">Credentials</h2>
        <p className="mt-1 text-[0.82rem] leading-relaxed text-muted">
          Submit your licence and supporting documents. An administrator reviews each record. A
          current verified nursing licence is required for assignments.
        </p>
        {credentialError && <Alert variant="error" className="mt-4">{credentialError}</Alert>}

        {credentials.length > 0 && (
          <div className="mt-4 space-y-2">
            {credentials.map((item) => (
              <div key={item.id} className="rounded-2xl bg-sage-50/70 px-4 py-3">
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <p className="text-[0.86rem] font-medium text-forest-950">{item.title}</p>
                    <p className="text-[0.75rem] text-muted">
                      {item.kind_label} · {item.reference_number}
                      {item.expires_on ? ` · Expires ${formatDate(item.expires_on)}` : ''}
                    </p>
                    {item.review_note && <p className="mt-1 text-[0.75rem] text-red-700">{item.review_note}</p>}
                  </div>
                  <div className="flex items-center gap-2">
                    <Badge tone={credentialTone(item.status)}>{item.status_label}</Badge>
                    {item.status !== 'verified' && (
                      <button
                        type="button"
                        className="text-[0.74rem] text-muted underline underline-offset-2 hover:text-red-700"
                        onClick={() => void removeCredential(item.id)}
                      >
                        Remove
                      </button>
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}

        <form onSubmit={addCredential} className="mt-5 space-y-3 rounded-2xl border border-forest-900/10 p-4">
          <p className="text-[0.82rem] font-semibold text-forest-950">Add a credential</p>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="credential-kind" className="field-label">Type</label>
              <select
                id="credential-kind"
                className="field-input py-2 text-[0.86rem]"
                value={credential.kind}
                onChange={(event) => setCredential((current) => ({ ...current, kind: event.target.value }))}
              >
                {credentialKinds.map((kind) => (
                  <option key={kind.value} value={kind.value}>{kind.label}</option>
                ))}
              </select>
            </div>
            <div>
              <label htmlFor="credential-title" className="field-label">Title</label>
              <input
                id="credential-title"
                className="field-input py-2 text-[0.86rem]"
                value={credential.title}
                onChange={(event) => setCredential((current) => ({ ...current, title: event.target.value }))}
                required
                maxLength={120}
              />
            </div>
            <div>
              <label htmlFor="credential-reference" className="field-label">Reference number</label>
              <input
                id="credential-reference"
                className="field-input py-2 text-[0.86rem]"
                value={credential.reference_number}
                onChange={(event) => setCredential((current) => ({ ...current, reference_number: event.target.value }))}
                required
                maxLength={80}
              />
            </div>
            <div>
              <label htmlFor="credential-issuer" className="field-label">Issuer</label>
              <input
                id="credential-issuer"
                className="field-input py-2 text-[0.86rem]"
                value={credential.issuer}
                onChange={(event) => setCredential((current) => ({ ...current, issuer: event.target.value }))}
                maxLength={120}
              />
            </div>
            <div>
              <label htmlFor="credential-issued" className="field-label">Issue date</label>
              <input
                id="credential-issued"
                type="date"
                className="field-input py-2 text-[0.86rem]"
                value={credential.issued_on}
                onChange={(event) => setCredential((current) => ({ ...current, issued_on: event.target.value }))}
              />
            </div>
            <div>
              <label htmlFor="credential-expires" className="field-label">Expiry date</label>
              <input
                id="credential-expires"
                type="date"
                className="field-input py-2 text-[0.86rem]"
                value={credential.expires_on}
                onChange={(event) => setCredential((current) => ({ ...current, expires_on: event.target.value }))}
              />
            </div>
          </div>
          <Button type="submit" variant="secondary" size="sm" loading={credentialSaving}>
            Submit for review
          </Button>
        </form>
      </section>

      <section className="rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.07]">
        <h2 className="font-display text-xl text-forest-950">Supporting documents</h2>
        <p className="mt-1 text-[0.82rem] leading-relaxed text-muted">
          Upload a PDF, PNG or JPEG of your licence or identity document. Files are encrypted before
          they are stored and are only opened by you and reviewing administrators.
        </p>
        {documentError && <Alert variant="error" className="mt-4">{documentError}</Alert>}

        {documents.length > 0 && (
          <div className="mt-4 divide-y divide-forest-900/[0.07]">
            {documents.map((item) => (
              <div key={item.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
                <div className="min-w-0">
                  <p className="truncate text-[0.86rem] font-medium text-forest-950">
                    {item.original_name}
                  </p>
                  <p className="text-[0.74rem] text-muted">
                    {(item.size_bytes / 1024).toFixed(0)} KB · uploaded {formatDate(item.uploaded_at)}
                    {item.credential_title ? ` · ${item.credential_title}` : ''}
                  </p>
                </div>
                <div className="flex items-center gap-2">
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    loading={documentBusy === item.id}
                    onClick={() => void downloadDocument(item)}
                  >
                    Open
                  </Button>
                  <button
                    type="button"
                    className="text-[0.74rem] text-muted underline underline-offset-2 hover:text-red-700"
                    onClick={() => void removeDocument(item)}
                  >
                    Remove
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}

        <div className="mt-4 rounded-2xl border border-forest-900/10 p-4">
          <input
            ref={fileInput}
            id="credential-file"
            type="file"
            accept="application/pdf,image/png,image/jpeg"
            className="block w-full text-[0.8rem] text-forest-950 file:mr-3 file:rounded-full file:border-0 file:bg-forest-900 file:px-4 file:py-2 file:text-[0.78rem] file:font-medium file:text-bone"
            onChange={(event) => {
              const file = event.target.files?.[0]
              if (file) void uploadDocument(file)
            }}
          />
          <p className="mt-2 text-[0.72rem] text-muted">
            Maximum 5 MB. The file is encrypted at rest and never shared with the public site.
          </p>
          {documentBusy === 'upload' && (
            <p className="mt-2 flex items-center gap-2 text-[0.78rem] text-muted">
              <Spinner className="h-4 w-4" /> Uploading and encrypting…
            </p>
          )}
        </div>
      </section>
    </div>
  )
}
