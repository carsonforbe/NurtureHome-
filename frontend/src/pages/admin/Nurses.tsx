import { useEffect, useState } from 'react'
import { useAuth } from '../../context/AuthContext'
import { Alert, Badge, Button, EmptyState, Spinner } from '../../components/ui'
import { Shield } from '../../components/icons'
import { api, ApiError, type AdminCredential, type AdminNurseDetail, type OperationsNurse } from '../../lib/api'
import { formatDate, formatDateTime } from '../../lib/format'
import LoadMore from '../../components/LoadMore'

const weekdays = ['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun']

export default function Nurses() {
  const { user } = useAuth()
  const [nurses, setNurses] = useState<OperationsNurse[] | null>(null)
  const [credentials, setCredentials] = useState<AdminCredential[]>([])
  const [credentialTotal, setCredentialTotal] = useState(0)
  const [credentialPage, setCredentialPage] = useState(1)
  const [credentialsLoadingMore, setCredentialsLoadingMore] = useState(false)
  const [detail, setDetail] = useState<AdminNurseDetail | null>(null)
  const [documentBusy, setDocumentBusy] = useState('')
  const [documentError, setDocumentError] = useState('')
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState('')
  const [notes, setNotes] = useState<Record<string, string>>({})

  function reload() {
    return Promise.all([api.operationsNurses(), api.adminCredentials('pending', 1, 20)])
      .then(([nurseList, credentialList]) => {
        setNurses(nurseList)
        setCredentials(credentialList.results)
        setCredentialTotal(credentialList.count)
        setCredentialPage(credentialList.page)
      })
      .catch(() => setError('We could not load nurse records. Refresh the page to try again.'))
  }

  function loadMoreCredentials() {
    setCredentialsLoadingMore(true)
    api
      .adminCredentials('pending', credentialPage + 1, 20)
      .then((result) => {
        setCredentials((current) => [...current, ...result.results])
        setCredentialPage(result.page)
      })
      .catch(() => setError('We could not load more credentials.'))
      .finally(() => setCredentialsLoadingMore(false))
  }

  useEffect(() => {
    if (user?.role !== 'admin') return
    void reload()
  }, [user?.role])

  if (!user) return null
  if (user.role !== 'admin') {
    return (
      <div className="space-y-6">
        <h1 className="font-display text-[2rem] text-forest-950">Nurses</h1>
        <Alert variant="info">Only administrators can verify nurses.</Alert>
      </div>
    )
  }

  async function review(credential: AdminCredential, decision: 'verify' | 'reject') {
    setBusy(credential.id)
    setActionError('')
    try {
      await api.reviewCredential(credential.id, decision, notes[credential.id] || '')
      setNotice(
        `${credential.nurse_name}'s ${credential.kind_label.toLowerCase()} was ${
          decision === 'verify' ? 'verified' : 'rejected'
        }.`,
      )
      await reload()
      if (detail) setDetail(await api.adminNurse(detail.id))
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught.message : 'Could not save the review.')
    } finally {
      setBusy('')
    }
  }

  async function openNurse(profileId: string) {
    setBusy(profileId)
    setActionError('')
    try {
      setDetail(await api.adminNurse(profileId))
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught.message : 'Could not open this profile.')
    } finally {
      setBusy('')
    }
  }

  async function approve(nurse: OperationsNurse, approve: boolean) {
    setBusy(nurse.id)
    setActionError('')
    try {
      const updated = approve
        ? await api.verifyNurseProfile(nurse.id, notes[nurse.id] || '')
        : await api.revokeNurseVerification(nurse.id)
      setDetail(updated)
      setNotice(
        approve
          ? `${nurse.full_name} can now take visits once availability is set.`
          : `${nurse.full_name} is no longer verified.`,
      )
      await reload()
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught.message : 'Could not update verification.')
    } finally {
      setBusy('')
    }
  }

  async function toggleAccount(nurse: OperationsNurse) {
    setBusy(nurse.id)
    setActionError('')
    try {
      if (nurse.account_active) {
        await api.suspendAccount(nurse.user_id, 'nurses', 'Suspended from the nurse dashboard.')
        setNotice(`${nurse.full_name}'s account is suspended and signed out.`)
      } else {
        await api.restoreAccount(nurse.user_id, 'nurses')
        setNotice(`${nurse.full_name}'s account is active again.`)
      }
      await reload()
      if (detail) setDetail(await api.adminNurse(detail.id))
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught.message : 'Could not change the account.')
    } finally {
      setBusy('')
    }
  }

  return (
    <div className="space-y-7">
      <header>
        <p className="eyebrow">Operations</p>
        <h1 className="mt-2 font-display text-[2.1rem] leading-[1.08] tracking-[-0.02em] text-forest-950 sm:text-[2.5rem]">
          Nurses and credentials
        </h1>
        <p className="mt-2 max-w-2xl text-[0.92rem] leading-relaxed text-muted">
          Check each licence against the nursing council register. Only verified nurses with a
          current licence can receive visits.
        </p>
      </header>

      {error && <Alert variant="error">{error}</Alert>}
      {actionError && <Alert variant="error">{actionError}</Alert>}
      {notice && <Alert variant="success">{notice}</Alert>}

      <section className="space-y-3" aria-label="Credential review queue">
        <div className="flex items-center justify-between">
          <h2 className="font-display text-xl text-forest-950">Credential review queue</h2>
          <Badge tone={credentialTotal ? 'gold' : 'sage'}>{credentialTotal} pending</Badge>
        </div>

        {!nurses && !error && (
          <div className="flex items-center gap-3 py-6 text-sm text-muted">
            <Spinner className="h-5 w-5" /> Loading credentials…
          </div>
        )}

        {nurses && credentialTotal === 0 && (
          <EmptyState
            title="Nothing waiting for review"
            description="Submitted licences and identity documents will appear here."
          />
        )}

        {credentials.map((credential) => (
          <article key={credential.id} className="rounded-3xl bg-white p-5 ring-1 ring-forest-950/[0.07]">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone="gold">{credential.kind_label}</Badge>
                  <span className="font-mono text-[0.7rem] text-muted">{credential.reference_number}</span>
                </div>
                <h3 className="mt-2 font-display text-lg text-forest-950">{credential.nurse_name}</h3>
                <p className="text-[0.82rem] text-muted">
                  {credential.title}
                  {credential.issuer ? ` · ${credential.issuer}` : ''}
                </p>
                <p className="mt-1 text-[0.78rem] text-muted">
                  {credential.expires_on ? `Expires ${formatDate(credential.expires_on)}` : 'No expiry given'}
                  {' · '}submitted {formatDateTime(credential.created_at)}
                </p>
              </div>
              <div className="w-full max-w-xs space-y-2">
                <input
                  className="field-input py-2 text-[0.82rem]"
                  placeholder="Review note (optional)"
                  aria-label={`Review note for ${credential.nurse_name}`}
                  value={notes[credential.id] || ''}
                  onChange={(event) =>
                    setNotes((current) => ({ ...current, [credential.id]: event.target.value }))
                  }
                />
                <div className="flex gap-2">
                  <Button
                    size="sm"
                    loading={busy === credential.id}
                    onClick={() => void review(credential, 'verify')}
                  >
                    Verify
                  </Button>
                  <Button
                    size="sm"
                    variant="danger"
                    loading={busy === credential.id}
                    onClick={() => void review(credential, 'reject')}
                  >
                    Reject
                  </Button>
                </div>
              </div>
            </div>
          </article>
        ))}

        {credentialTotal > 0 && (
          <LoadMore
            shown={credentials.length}
            total={credentialTotal}
            loading={credentialsLoadingMore}
            onClick={loadMoreCredentials}
          />
        )}
      </section>

      <section className="space-y-3" aria-label="Nurse roster">
        <h2 className="font-display text-xl text-forest-950">Nurse roster</h2>
        {nurses && nurses.length === 0 && (
          <EmptyState title="No nurse accounts" description="Nurse accounts appear here after registration." />
        )}
        {nurses?.map((nurse) => (
          <article key={nurse.id} className="rounded-3xl bg-white p-5 ring-1 ring-forest-950/[0.07]">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={nurse.verified ? 'emerald' : 'muted'}>
                    {nurse.verified ? 'Verified' : 'Not verified'}
                  </Badge>
                  {!nurse.account_active && <Badge tone="gold">Suspended</Badge>}
                  {nurse.pending_credentials > 0 && (
                    <Badge tone="gold">{nurse.pending_credentials} to review</Badge>
                  )}
                </div>
                <h3 className="mt-2 font-display text-lg text-forest-950">{nurse.full_name}</h3>
                <p className="text-[0.82rem] text-muted">
                  {nurse.email}
                  {nurse.specialities ? ` · ${nurse.specialities}` : ''}
                </p>
                <p className="mt-1 flex items-center gap-1.5 text-[0.78rem] text-muted">
                  <Shield className="h-3.5 w-3.5" />
                  {nurse.is_assignable
                    ? 'Ready for visits'
                    : nurse.assignability_reason || 'Not ready for visits'}
                </p>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button variant="secondary" size="sm" onClick={() => void openNurse(nurse.id)}>
                  Open record
                </Button>
                {nurse.verified ? (
                  <Button
                    variant="danger"
                    size="sm"
                    loading={busy === nurse.id}
                    onClick={() => void approve(nurse, false)}
                  >
                    Withdraw verification
                  </Button>
                ) : (
                  <Button size="sm" loading={busy === nurse.id} onClick={() => void approve(nurse, true)}>
                    Verify profile
                  </Button>
                )}
                <Button
                  variant="ghost"
                  size="sm"
                  loading={busy === nurse.id}
                  onClick={() => void toggleAccount(nurse)}
                >
                  {nurse.account_active ? 'Suspend account' : 'Restore account'}
                </Button>
              </div>
            </div>

            {detail && detail.id === nurse.id && (
              <div className="mt-4 space-y-4 rounded-2xl bg-sage-50/70 p-4 text-[0.82rem] text-forest-900">
                <div className="grid gap-2 sm:grid-cols-2">
                  <p>Registration: {detail.registration_number || 'Not given'}</p>
                  <p>
                    Licence expiry:{' '}
                    {detail.current_license?.expires_on
                      ? formatDate(detail.current_license.expires_on)
                      : 'No current licence'}
                  </p>
                  <p>Second factor: {detail.mfa_enabled ? 'Enrolled' : 'Not enrolled'}</p>
                  <p>Office use: {detail.qualifications || 'None recorded'}</p>
                </div>
                <div>
                  <p className="text-[0.7rem] font-semibold uppercase tracking-[0.14em] text-muted">
                    Weekly availability
                  </p>
                  {detail.availability.length === 0 ? (
                    <p className="mt-1 text-muted">No weekly availability yet.</p>
                  ) : (
                    <p className="mt-1">
                      {detail.availability
                        .map(
                          (slot) =>
                            `${weekdays[slot.weekday]} ${slot.start_time}–${slot.end_time}`,
                        )
                        .join(' · ')}
                    </p>
                  )}
                </div>
                <div>
                  <p className="text-[0.7rem] font-semibold uppercase tracking-[0.14em] text-muted">
                    Credentials
                  </p>
                  {detail.credentials.length === 0 ? (
                    <p className="mt-1 text-muted">None submitted.</p>
                  ) : (
                    <ul className="mt-1 space-y-1">
                      {detail.credentials.map((item) => (
                        <li key={item.id}>
                          {item.title} · {item.reference_number} · {item.status_label}
                          {item.review_note ? ` · ${item.review_note}` : ''}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
                <div>
                  <p className="text-[0.7rem] font-semibold uppercase tracking-[0.14em] text-muted">
                    Documents
                  </p>
                  {documentError && (
                    <p className="mt-1 text-[0.78rem] text-red-700">{documentError}</p>
                  )}
                  {detail.documents.length === 0 ? (
                    <p className="mt-1 text-muted">No files uploaded.</p>
                  ) : (
                    <ul className="mt-1 space-y-1.5">
                      {detail.documents.map((item) => (
                        <li key={item.id} className="flex flex-wrap items-center justify-between gap-2">
                          <span className="min-w-0 truncate">
                            {item.original_name} · {(item.size_bytes / 1024).toFixed(0)} KB
                            {item.credential_title ? ` · ${item.credential_title}` : ''}
                          </span>
                          <Button
                            type="button"
                            variant="secondary"
                            size="sm"
                            loading={documentBusy === item.id}
                            onClick={() => {
                              setDocumentError('')
                              setDocumentBusy(item.id)
                              api
                                .downloadAdminDocument(item.id)
                                .catch((caught) =>
                                  setDocumentError(
                                    caught instanceof ApiError
                                      ? caught.message
                                      : 'Could not download this file.',
                                  ),
                                )
                                .finally(() => setDocumentBusy(''))
                            }}
                          >
                            Download
                          </Button>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
                {detail.time_off.length > 0 && (
                  <div>
                    <p className="text-[0.7rem] font-semibold uppercase tracking-[0.14em] text-muted">
                      Time off
                    </p>
                    <ul className="mt-1 space-y-1">
                      {detail.time_off.map((leave) => (
                        <li key={leave.id}>
                          {formatDate(leave.start_date)} to {formatDate(leave.end_date)}
                          {leave.reason ? ` · ${leave.reason}` : ''}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            )}
          </article>
        ))}
      </section>
    </div>
  )
}
