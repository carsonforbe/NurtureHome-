import { useEffect, useState, type FormEvent } from 'react'
import { useNavigate } from 'react-router-dom'
import { QRCodeSVG } from 'qrcode.react'
import { useAuth } from '../../context/AuthContext'
import { Alert, Badge, Button, EmptyState, Input, Spinner } from '../../components/ui'
import { Check, Copy, Download, Key, Lock, Shield } from '../../components/icons'
import {
  api,
  ApiError,
  getAccessToken,
  type Session,
  type SetupInfo,
} from '../../lib/api'

function describeAgent(userAgent: string) {
  if (!userAgent) return 'Unknown device'
  const browser = /Edg\//.test(userAgent)
    ? 'Edge'
    : /Firefox\//.test(userAgent)
      ? 'Firefox'
      : /Chrome\//.test(userAgent)
        ? 'Chrome'
        : /Safari\//.test(userAgent)
          ? 'Safari'
          : 'Browser'
  const system = /Android/.test(userAgent)
    ? 'Android'
    : /iPhone|iPad/.test(userAgent)
      ? 'iOS'
      : /Mac OS X/.test(userAgent)
        ? 'macOS'
        : /Windows/.test(userAgent)
          ? 'Windows'
          : /Linux/.test(userAgent)
            ? 'Linux'
            : ''
  return system ? `${browser} on ${system}` : browser
}

function formatDate(value: string) {
  return new Date(value).toLocaleString('en-GB', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  })
}

function copy(value: string) {
  navigator.clipboard?.writeText(value).catch(() => undefined)
}

export default function Security() {
  const { user, refreshUser, clearSession } = useAuth()
  const navigate = useNavigate()

  const [sessions, setSessions] = useState<Session[] | null>(null)
  const [sessionsError, setSessionsError] = useState('')
  const [revoking, setRevoking] = useState<string | null>(null)

  const [setupInfo, setSetupInfo] = useState<SetupInfo | null>(null)
  const [mfaCode, setMfaCode] = useState('')
  const [mfaError, setMfaError] = useState('')
  const [mfaLoading, setMfaLoading] = useState(false)
  const [newRecovery, setNewRecovery] = useState<string[] | null>(null)

  const [rotatePassword, setRotatePassword] = useState('')
  const [rotateCode, setRotateCode] = useState('')
  const [rotateError, setRotateError] = useState('')
  const [rotateLoading, setRotateLoading] = useState(false)
  const [rotatedCodes, setRotatedCodes] = useState<string[] | null>(null)

  const [disablePassword, setDisablePassword] = useState('')
  const [disableCode, setDisableCode] = useState('')
  const [disableError, setDisableError] = useState('')
  const [disableLoading, setDisableLoading] = useState(false)

  const [currentPassword, setCurrentPassword] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [confirmPassword, setConfirmPassword] = useState('')
  const [passwordError, setPasswordError] = useState('')
  const [passwordField, setPasswordField] = useState('')
  const [passwordLoading, setPasswordLoading] = useState(false)
  const [passwordDone, setPasswordDone] = useState(false)

  async function loadSessions() {
    setSessionsError('')
    try {
      setSessions(await api.sessions())
    } catch {
      setSessionsError('We could not load your sessions. Refresh the page to try again.')
    }
  }

  useEffect(() => {
    void loadSessions()
  }, [])

  if (!user) return null

  async function startMfaSetup() {
    setMfaError('')
    setMfaLoading(true)
    try {
      const info = await api.setupMfaForSession()
      setSetupInfo(info)
    } catch (caught) {
      setMfaError(caught instanceof ApiError ? caught.message : 'Could not start setup. Try again.')
    } finally {
      setMfaLoading(false)
    }
  }

  async function activateMfaCode(event: FormEvent) {
    event.preventDefault()
    setMfaError('')
    if (!/^\d{6}$/.test(mfaCode.trim())) {
      setMfaError('Enter the 6-digit code from your authenticator app.')
      return
    }
    const accessToken = getAccessToken()
    if (!accessToken) {
      setMfaError('Your session expired. Sign in again.')
      return
    }
    setMfaLoading(true)
    try {
      const result = await api.activateMfa(accessToken, mfaCode.trim())
      setNewRecovery(result.recovery_codes)
      setSetupInfo(null)
      setMfaCode('')
      await refreshUser()
    } catch (caught) {
      setMfaError(caught instanceof ApiError ? caught.message : 'Could not confirm the code.')
    } finally {
      setMfaLoading(false)
    }
  }

  async function disableMfa(event: FormEvent) {
    event.preventDefault()
    setDisableError('')
    setDisableLoading(true)
    try {
      await api.disableMfa(disablePassword, disableCode)
      clearSession()
      navigate('/login', {
        replace: true,
        state: { message: 'Second factor disabled. Sign in again to continue.' },
      })
    } catch (caught) {
      setDisableError(caught instanceof ApiError ? caught.message : 'Could not disable second factor.')
    } finally {
      setDisableLoading(false)
    }
  }

  async function revokeSession(session: Session) {
    setRevoking(session.id)
    try {
      await api.revokeSession(session.id)
      if (session.current) {
        clearSession()
        navigate('/login', { replace: true, state: { message: 'That session was signed out.' } })
        return
      }
      await loadSessions()
    } catch {
      setSessionsError('Could not revoke that session. Try again.')
    } finally {
      setRevoking(null)
    }
  }

  async function changePassword(event: FormEvent) {
    event.preventDefault()
    setPasswordError('')
    setPasswordField('')
    if (newPassword !== confirmPassword) {
      setPasswordField('The two passwords do not match.')
      return
    }
    setPasswordLoading(true)
    try {
      await api.changePassword(currentPassword, newPassword)
      setPasswordDone(true)
      clearSession()
    } catch (caught) {
      if (caught instanceof ApiError) {
        setPasswordError(caught.message)
        setPasswordField(
          caught.fields.current_password || caught.fields.new_password || '',
        )
      } else {
        setPasswordError('Could not change your password. Try again.')
      }
    } finally {
      setPasswordLoading(false)
    }
  }

  async function rotateRecovery(event: FormEvent) {
    event.preventDefault()
    setRotateError('')
    setRotatedCodes(null)
    setRotateLoading(true)
    try {
      const result = await api.rotateRecoveryCodes(rotatePassword, rotateCode.trim())
      setRotatedCodes(result.recovery_codes)
      setRotatePassword('')
      setRotateCode('')
    } catch (caught) {
      setRotateError(
        caught instanceof ApiError ? caught.message : 'Could not create new recovery codes.',
      )
    } finally {
      setRotateLoading(false)
    }
  }

  function downloadRecovery(codes: string[] | null = newRecovery) {
    if (!codes) return
    const text = [
      'Nurture Homecare — recovery codes',
      `Account: ${user?.email}`,
      '',
      'Each code can be used once. Store them offline.',
      '',
      ...codes,
    ].join('\n')
    const url = URL.createObjectURL(new Blob([text], { type: 'text/plain' }))
    const link = document.createElement('a')
    link.href = url
    link.download = 'mobile-nurse-recovery-codes.txt'
    link.click()
    URL.revokeObjectURL(url)
  }

  return (
    <div className="space-y-6">
      <header>
        <p className="eyebrow">Account protection</p>
        <h1 className="mt-3 font-display text-[2.1rem] leading-[1.1] tracking-[-0.02em] text-forest-950 sm:text-[2.5rem]">
          Security centre
        </h1>
        <p className="mt-3 max-w-2xl text-[0.95rem] leading-relaxed text-muted">
          Manage how you sign in, review active sessions and protect access to your health
          information.
        </p>
      </header>

      {/* Second factor */}
      <section className="rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.07] sm:p-7">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="flex items-start gap-4">
            <span className="grid h-11 w-11 shrink-0 place-items-center rounded-2xl bg-sage-100 text-forest-700">
              <Shield className="h-5 w-5" />
            </span>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="font-display text-xl text-forest-950">Authenticator app</h2>
                <Badge tone={user.mfa_enabled ? 'emerald' : 'muted'}>
                  {user.mfa_enabled ? 'On' : 'Off'}
                </Badge>
              </div>
              <p className="mt-1.5 max-w-xl text-[0.86rem] leading-relaxed text-muted">
                A time-based code from your authenticator app is required after your password.
                {user.mfa_required
                  ? ' This is mandatory for nurses and administrators.'
                  : ' We recommend it for every account.'}
              </p>
            </div>
          </div>
          {!user.mfa_enabled && !setupInfo && (
            <Button type="button" variant="secondary" onClick={() => void startMfaSetup()} loading={mfaLoading}>
              Set up authenticator
            </Button>
          )}
        </div>

        {mfaError && <Alert variant="error" className="mt-5">{mfaError}</Alert>}

        {newRecovery && (
          <div className="mt-5 rounded-2xl bg-sage-50 p-5 ring-1 ring-inset ring-sage-200">
            <div className="flex items-center gap-2">
              <Check className="h-4 w-4 text-forest-700" />
              <p className="text-sm font-semibold text-forest-950">Second factor is now active.</p>
            </div>
            <p className="mt-1.5 text-[0.82rem] text-muted">
              Save these recovery codes. Each code works once.
            </p>
            <div className="mt-4 grid grid-cols-2 gap-2 font-mono text-[0.88rem] text-forest-950">
              {newRecovery.map((item) => (
                <span key={item} className="rounded-lg bg-white px-2.5 py-1.5 text-center ring-1 ring-inset ring-forest-900/10">
                  {item}
                </span>
              ))}
            </div>
            <div className="mt-3 flex gap-2">
              <Button type="button" variant="secondary" size="sm" onClick={() => copy(newRecovery.join('\n'))}>
                <Copy className="h-3.5 w-3.5" /> Copy
              </Button>
              <Button type="button" variant="secondary" size="sm" onClick={() => downloadRecovery()}>
                <Download className="h-3.5 w-3.5" /> Download
              </Button>
              <Button type="button" variant="ghost" size="sm" onClick={() => setNewRecovery(null)}>
                Dismiss
              </Button>
            </div>
          </div>
        )}

        {setupInfo && (
          <div className="mt-6 grid gap-6 rounded-2xl bg-sage-50 p-5 ring-1 ring-inset ring-sage-200 md:grid-cols-[auto_1fr]">
            <div className="rounded-xl bg-white p-2.5">
              <QRCodeSVG value={setupInfo.otpauth_uri} size={150} bgColor="#FFFFFF" fgColor="#0A3D32" level="M" />
            </div>
            <div>
              <p className="text-sm font-semibold text-forest-950">Scan and confirm</p>
              <p className="mt-1 text-[0.82rem] leading-relaxed text-muted">
                Scan the code with your authenticator app, then enter the current 6-digit code.
              </p>
              <div className="mt-3 flex items-center gap-2 rounded-xl bg-white px-3 py-2 ring-1 ring-inset ring-forest-900/10">
                <code className="flex-1 break-all font-mono text-[0.74rem] text-forest-900">
                  {setupInfo.secret}
                </code>
                <button
                  type="button"
                  onClick={() => copy(setupInfo.secret)}
                  className="grid h-7 w-7 place-items-center rounded-full text-forest-700 hover:bg-forest-50"
                  aria-label="Copy setup key"
                >
                  <Copy className="h-3.5 w-3.5" />
                </button>
              </div>
              <form onSubmit={activateMfaCode} className="mt-4 flex flex-col gap-3 sm:flex-row sm:items-end">
                <div className="w-full sm:w-40">
                  <Input
                    label="6-digit code"
                    inputMode="numeric"
                    autoComplete="one-time-code"
                    maxLength={6}
                    placeholder="000000"
                    value={mfaCode}
                    onChange={(event) => setMfaCode(event.target.value.replace(/\D/g, ''))}
                  />
                </div>
                <Button type="submit" loading={mfaLoading} className="sm:mb-[1px]">
                  Confirm
                </Button>
                <Button
                  type="button"
                  variant="ghost"
                  onClick={() => {
                    setSetupInfo(null)
                    setMfaCode('')
                    setMfaError('')
                  }}
                  className="sm:mb-[1px]"
                >
                  Cancel
                </Button>
              </form>
            </div>
          </div>
        )}

        {user.mfa_enabled && (
          <details className="mt-6 rounded-2xl border border-forest-900/10 p-4">
            <summary className="cursor-pointer text-[0.84rem] font-medium text-forest-900">
              Replace recovery codes
            </summary>
            <p className="mt-3 text-[0.8rem] leading-relaxed text-muted">
              Create a fresh set of eight codes. Every old code stops working at once. Confirm with
              your password and a current code.
            </p>
            {rotateError && <Alert variant="error" className="mt-3">{rotateError}</Alert>}
            <form onSubmit={rotateRecovery} className="mt-3 space-y-3">
              <div className="grid gap-3 sm:grid-cols-2">
                <Input
                  label="Password"
                  type="password"
                  autoComplete="current-password"
                  value={rotatePassword}
                  onChange={(event) => setRotatePassword(event.target.value)}
                  required
                />
                <Input
                  label="Current code"
                  inputMode="numeric"
                  maxLength={16}
                  placeholder="000000"
                  value={rotateCode}
                  onChange={(event) => setRotateCode(event.target.value)}
                  required
                />
              </div>
              <Button type="submit" variant="secondary" size="sm" loading={rotateLoading}>
                Create new recovery codes
              </Button>
            </form>
            {rotatedCodes && (
              <div className="mt-4 rounded-xl bg-sage-50 p-4 ring-1 ring-inset ring-sage-200">
                <p className="text-[0.82rem] font-semibold text-forest-950">
                  Your new codes replace the old set.
                </p>
                <div className="mt-3 grid grid-cols-2 gap-2 font-mono text-[0.88rem] text-forest-950">
                  {rotatedCodes.map((item) => (
                    <span
                      key={item}
                      className="rounded-lg bg-white px-2.5 py-1.5 text-center ring-1 ring-inset ring-forest-900/10"
                    >
                      {item}
                    </span>
                  ))}
                </div>
                <div className="mt-3 flex gap-2">
                  <Button type="button" variant="secondary" size="sm" onClick={() => copy(rotatedCodes.join('\n'))}>
                    <Copy className="h-3.5 w-3.5" /> Copy
                  </Button>
                  <Button type="button" variant="secondary" size="sm" onClick={() => downloadRecovery(rotatedCodes)}>
                    <Download className="h-3.5 w-3.5" /> Download
                  </Button>
                  <Button type="button" variant="ghost" size="sm" onClick={() => setRotatedCodes(null)}>
                    Dismiss
                  </Button>
                </div>
              </div>
            )}
          </details>
        )}

        {user.mfa_enabled && !user.mfa_required && (
          <details className="mt-6 rounded-2xl border border-forest-900/10 p-4">
            <summary className="cursor-pointer text-[0.84rem] font-medium text-forest-900">
              Turn off second factor
            </summary>
            <form onSubmit={disableMfa} className="mt-4 space-y-3">
              <p className="text-[0.82rem] leading-relaxed text-muted">
                This lowers your account protection. You will be signed out of all devices.
              </p>
              {disableError && <Alert variant="error">{disableError}</Alert>}
              <div className="grid gap-3 sm:grid-cols-2">
                <Input
                  label="Password"
                  type="password"
                  autoComplete="current-password"
                  value={disablePassword}
                  onChange={(event) => setDisablePassword(event.target.value)}
                  required
                />
                <Input
                  label="Current code"
                  inputMode="numeric"
                  maxLength={16}
                  placeholder="000000"
                  value={disableCode}
                  onChange={(event) => setDisableCode(event.target.value)}
                  required
                />
              </div>
              <Button type="submit" variant="danger" size="sm" loading={disableLoading}>
                Turn off second factor
              </Button>
            </form>
          </details>
        )}
      </section>

      {/* Sessions */}
      <section className="rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.07] sm:p-7">
        <div className="flex items-start justify-between gap-4">
          <div className="flex items-start gap-4">
            <span className="grid h-11 w-11 shrink-0 place-items-center rounded-2xl bg-sage-100 text-forest-700">
              <Key className="h-5 w-5" />
            </span>
            <div>
              <h2 className="font-display text-xl text-forest-950">Active sessions</h2>
              <p className="mt-1.5 text-[0.86rem] leading-relaxed text-muted">
                Devices signed in to your account. Revoke anything you do not recognise.
              </p>
            </div>
          </div>
          <Button type="button" variant="ghost" size="sm" onClick={() => void loadSessions()}>
            Refresh
          </Button>
        </div>

        <div className="mt-5">
          {sessionsError && <Alert variant="error">{sessionsError}</Alert>}
          {!sessions && !sessionsError ? (
            <div className="flex items-center gap-3 py-6 text-sm text-muted">
              <Spinner className="h-4 w-4" /> Loading sessions…
            </div>
          ) : sessions && sessions.length === 0 ? (
            <EmptyState title="No active sessions" description="Sign in again to start a new session." />
          ) : (
            <ul className="divide-y divide-forest-900/[0.07]">
              {sessions?.map((session) => (
                <li key={session.id} className="flex flex-col gap-3 py-4 sm:flex-row sm:items-center sm:justify-between">
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <p className="text-[0.88rem] font-medium text-forest-950">
                        {describeAgent(session.user_agent)}
                      </p>
                      {session.current && <Badge tone="sage">This device</Badge>}
                    </div>
                    <p className="mt-0.5 text-[0.76rem] text-muted">
                      {session.ip_address || 'IP unavailable'} · Started {formatDate(session.created_at)}
                    </p>
                  </div>
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    loading={revoking === session.id}
                    onClick={() => void revokeSession(session)}
                  >
                    Sign out
                  </Button>
                </li>
              ))}
            </ul>
          )}
        </div>
      </section>

      {/* Password */}
      <section className="rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.07] sm:p-7">
        <div className="flex items-start gap-4">
          <span className="grid h-11 w-11 shrink-0 place-items-center rounded-2xl bg-sage-100 text-forest-700">
            <Lock className="h-5 w-5" />
          </span>
          <div>
            <h2 className="font-display text-xl text-forest-950">Password</h2>
            <p className="mt-1.5 text-[0.86rem] leading-relaxed text-muted">
              Changing your password signs out every device, including this one.
            </p>
          </div>
        </div>

        {passwordDone ? (
          <div className="mt-5 space-y-4">
            <Alert variant="success">Your password has been changed. Sign in again with it.</Alert>
            <Button
              type="button"
              onClick={() => navigate('/login', { replace: true })}
            >
              Go to sign in
            </Button>
          </div>
        ) : (
          <form onSubmit={changePassword} className="mt-5 space-y-4">
            {passwordError && <Alert variant="error">{passwordError}</Alert>}
            <Input
              label="Current password"
              type="password"
              autoComplete="current-password"
              value={currentPassword}
              onChange={(event) => setCurrentPassword(event.target.value)}
              required
            />
            <div className="grid gap-4 sm:grid-cols-2">
              <Input
                label="New password"
                type="password"
                autoComplete="new-password"
                value={newPassword}
                onChange={(event) => setNewPassword(event.target.value)}
                hint="At least 10 characters."
                required
              />
              <Input
                label="Confirm new password"
                type="password"
                autoComplete="new-password"
                value={confirmPassword}
                onChange={(event) => setConfirmPassword(event.target.value)}
                error={passwordField}
                required
              />
            </div>
            <Button type="submit" loading={passwordLoading}>
              Change password
            </Button>
          </form>
        )}
      </section>

      <section className="flex flex-col gap-4 rounded-3xl border border-forest-900/10 bg-sage-50/60 p-6 sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="font-display text-lg text-forest-950">Sign out everywhere</p>
          <p className="mt-1 text-[0.84rem] text-muted">
            End all sessions and require a fresh sign-in on every device.
          </p>
        </div>
        <Button
          type="button"
          variant="secondary"
          onClick={async () => {
            try {
              await api.logoutAll()
            } catch {
              // The local session is cleared even if the server call fails.
            }
            clearSession()
            navigate('/login', { replace: true })
          }}
        >
          Sign out of all devices
        </Button>
      </section>
    </div>
  )
}
