import { useCallback, useEffect, useState, type FormEvent } from 'react'
import { Link, Navigate, useLocation, useNavigate } from 'react-router-dom'
import { QRCodeSVG } from 'qrcode.react'
import AuthLayout from '../components/AuthLayout'
import { Copy, Download, Shield } from '../components/icons'
import { Alert, Button, Input, Spinner } from '../components/ui'
import { useAuth } from '../context/AuthContext'
import { api, ApiError, type SetupInfo } from '../lib/api'

interface MfaLocationState {
  mfaToken?: string
  setupRequired?: boolean
  email?: string
}

function copyText(value: string) {
  navigator.clipboard?.writeText(value).catch(() => undefined)
}

export default function Mfa() {
  const location = useLocation()
  const navigate = useNavigate()
  const { completeMfa, activateMfa } = useAuth()
  const state = location.state as MfaLocationState | null
  const setupRequired = state?.setupRequired ?? false

  const [setupInfo, setSetupInfo] = useState<SetupInfo | null>(null)
  const [setupLoading, setSetupLoading] = useState(setupRequired)
  const [code, setCode] = useState('')
  const [recoveryCodes, setRecoveryCodes] = useState<string[] | null>(null)
  const [useRecovery, setUseRecovery] = useState(false)
  const [error, setError] = useState('')
  const [fieldError, setFieldError] = useState('')
  const [loading, setLoading] = useState(false)
  const [copied, setCopied] = useState(false)

  const loadSetup = useCallback(async () => {
    if (!state?.mfaToken) return
    setSetupLoading(true)
    try {
      const info = await api.setupMfaWithToken(state.mfaToken)
      setSetupInfo(info)
    } catch (caught) {
      setError(
        caught instanceof ApiError
          ? caught.message
          : 'Could not start authenticator setup. Sign in again.',
      )
    } finally {
      setSetupLoading(false)
    }
  }, [state?.mfaToken])

  useEffect(() => {
    if (setupRequired) void loadSetup()
  }, [setupRequired, loadSetup])

  if (!state?.mfaToken) {
    return <Navigate to="/login" replace />
  }

  async function handleVerify(event: FormEvent) {
    event.preventDefault()
    if (!state?.mfaToken) return
    setError('')
    setFieldError('')
    if (code.trim().length < 6) {
      setFieldError('Enter the 6-digit code from your authenticator app.')
      return
    }
    setLoading(true)
    try {
      await completeMfa(state.mfaToken, code.trim())
      navigate('/app', { replace: true })
    } catch (caught) {
      if (caught instanceof ApiError) {
        setFieldError(caught.message)
      } else {
        setError('Verification failed. Check your connection and try again.')
      }
    } finally {
      setLoading(false)
    }
  }

  async function handleActivate(event: FormEvent) {
    event.preventDefault()
    if (!state?.mfaToken) return
    setError('')
    setFieldError('')
    if (!/^\d{6}$/.test(code.trim())) {
      setFieldError('Enter the 6-digit code shown in your authenticator app.')
      return
    }
    setLoading(true)
    try {
      const result = await activateMfa(state.mfaToken, code.trim())
      setRecoveryCodes(result.recovery_codes)
    } catch (caught) {
      if (caught instanceof ApiError) {
        setFieldError(caught.message)
      } else {
        setError('Could not confirm the code. Check your connection and try again.')
      }
    } finally {
      setLoading(false)
    }
  }

  function downloadCodes() {
    if (!recoveryCodes) return
    const text = [
      'Nurture Homecare — recovery codes',
      `Account: ${state?.email || ''}`,
      '',
      'Each code can be used once. Store them somewhere safe and offline.',
      '',
      ...recoveryCodes,
    ].join('\n')
    const blob = new Blob([text], { type: 'text/plain' })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = 'mobile-nurse-recovery-codes.txt'
    link.click()
    URL.revokeObjectURL(url)
  }

  if (recoveryCodes) {
    return (
      <AuthLayout
        eyebrow="Second factor enabled"
        title="Save your recovery codes."
        description="These are the only backup codes for your account. Each code works once."
      >
        <div className="rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.08]">
          <div className="grid grid-cols-2 gap-2 font-mono text-[0.95rem] tracking-wide text-forest-950">
            {recoveryCodes.map((item) => (
              <span key={item} className="rounded-xl bg-sage-50 px-3 py-2 text-center ring-1 ring-inset ring-sage-200">
                {item}
              </span>
            ))}
          </div>
          <div className="mt-5 flex flex-wrap gap-2">
            <Button
              type="button"
              variant="secondary"
              size="sm"
              onClick={() => {
                copyText(recoveryCodes.join('\n'))
                setCopied(true)
                setTimeout(() => setCopied(false), 1800)
              }}
            >
              <Copy className="h-4 w-4" />
              {copied ? 'Copied' : 'Copy codes'}
            </Button>
            <Button type="button" variant="secondary" size="sm" onClick={downloadCodes}>
              <Download className="h-4 w-4" />
              Download
            </Button>
          </div>
        </div>
        <Alert variant="warning" className="mt-4">
          Keep these codes private. Anyone with a code can sign in to your account.
        </Alert>
        <Button
          type="button"
          size="lg"
          className="mt-6 w-full"
          onClick={() => navigate('/app', { replace: true })}
        >
          Continue to your portal
        </Button>
      </AuthLayout>
    )
  }

  return (
    <AuthLayout
      eyebrow="Second factor"
      title={setupRequired ? 'Protect your clinical account.' : 'One more step to sign in.'}
      description={
        setupRequired
          ? 'Nurses and administrators must use an authenticator app. This protects patient records.'
          : state?.email
            ? `Enter the code for ${state.email}.`
            : 'Enter the code from your authenticator app.'
      }
    >
      {setupLoading ? (
        <div className="flex flex-col items-center gap-3 rounded-3xl bg-white py-12 ring-1 ring-forest-950/[0.08]">
          <Spinner className="h-6 w-6 text-forest-700" />
          <p className="text-sm text-muted">Preparing your authenticator setup…</p>
        </div>
      ) : setupRequired && setupInfo ? (
        <form onSubmit={handleActivate} className="space-y-5">
          <div className="rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.08]">
            <div className="flex justify-center rounded-2xl bg-white p-3">
              <QRCodeSVG
                value={setupInfo.otpauth_uri}
                size={172}
                bgColor="#FFFFFF"
                fgColor="#0A3D32"
                level="M"
                title="Authenticator setup QR code"
              />
            </div>
            <ol className="mt-5 space-y-2 text-[0.84rem] leading-relaxed text-muted">
              <li>1. Open your authenticator app (Google Authenticator, Authy, 1Password).</li>
              <li>2. Scan the code, or enter the setup key below.</li>
              <li>3. Enter the 6-digit code to confirm.</li>
            </ol>
            <div className="mt-4 flex items-center gap-2 rounded-2xl bg-sage-50 px-3 py-2.5 ring-1 ring-inset ring-sage-200">
              <code className="flex-1 break-all font-mono text-[0.78rem] text-forest-900">
                {setupInfo.secret}
              </code>
              <button
                type="button"
                onClick={() => copyText(setupInfo.secret)}
                className="grid h-8 w-8 shrink-0 place-items-center rounded-full text-forest-700 hover:bg-white"
                aria-label="Copy setup key"
              >
                <Copy className="h-4 w-4" />
              </button>
            </div>
          </div>
          <Input
            label="Authentication code"
            inputMode="numeric"
            autoComplete="one-time-code"
            maxLength={6}
            placeholder="000000"
            value={code}
            onChange={(event) => setCode(event.target.value.replace(/\D/g, ''))}
            error={fieldError}
            required
          />
          {error && <Alert variant="error">{error}</Alert>}
          <Button type="submit" size="lg" className="w-full" loading={loading}>
            Enable second factor
          </Button>
        </form>
      ) : setupRequired ? (
        <div className="space-y-4">
          <Alert variant="error">
            {error || 'This setup link is no longer valid.'}
          </Alert>
          <Button type="button" className="w-full" onClick={() => navigate('/login')}>
            Sign in again
          </Button>
        </div>
      ) : (
        <form onSubmit={handleVerify} className="space-y-5">
          {error && <Alert variant="error">{error}</Alert>}
          <div className="flex items-center gap-3 rounded-2xl bg-sage-50 px-4 py-3 text-[0.82rem] leading-relaxed text-forest-900 ring-1 ring-inset ring-sage-200">
            <Shield className="h-5 w-5 shrink-0 text-forest-700" />
            Open your authenticator app and enter the current 6-digit code.
          </div>
          <Input
            label={useRecovery ? 'Recovery code' : 'Authentication code'}
            inputMode={useRecovery ? 'text' : 'numeric'}
            autoComplete="one-time-code"
            maxLength={useRecovery ? 16 : 6}
            placeholder={useRecovery ? 'ABCD-1234' : '000000'}
            value={code}
            onChange={(event) =>
              setCode(useRecovery ? event.target.value.toUpperCase() : event.target.value.replace(/\D/g, ''))
            }
            error={fieldError}
            required
          />
          <Button type="submit" size="lg" className="w-full" loading={loading}>
            Verify and continue
          </Button>
          <button
            type="button"
            onClick={() => {
              setUseRecovery((value) => !value)
              setCode('')
              setFieldError('')
            }}
            className="w-full text-center text-[0.82rem] font-medium text-forest-700 hover:text-forest-950"
          >
            {useRecovery ? 'Use an authenticator code instead' : 'Use a recovery code instead'}
          </button>
        </form>
      )}

      <p className="mt-8 text-center text-[0.8rem] text-muted">
        Wrong account?{' '}
        <Link to="/login" className="link-quiet">
          Sign in again
        </Link>
      </p>
    </AuthLayout>
  )
}
