import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import {
  AlertTriangle,
  ArrowRight,
  Calendar,
  Check,
  ChevronRight,
  Lock,
  Shield,
  UserIcon,
} from '../../components/icons'
import { Badge } from '../../components/ui'
import { api, type Appointment } from '../../lib/api'
import { formatDate, formatKes } from '../../lib/format'

const roleCopy = {
  patient: {
    eyebrow: 'Your care',
    title: 'Welcome to your care portal.',
    intro:
      'This is your private space for appointments, care records and the people you care for.',
    panelTitle: 'Your care timeline',
    panelBody:
      'Request a nurse visit, then follow its status here. Your care history stays private to your account.',
  },
  nurse: {
    eyebrow: 'Nurse workspace',
    title: 'Your clinical account is ready.',
    intro:
      'Your account meets the second-factor requirement for clinical access. Your schedule and assigned visits are in the nurse workspace.',
    panelTitle: 'Clinical workspace',
    panelBody:
      'Keep your availability and credentials current. Open a visit to record consent, observations and the visit summary.',
  },
  admin: {
    eyebrow: 'Administration',
    title: 'Operations at a glance.',
    intro:
      'Review bookings, verify nurses, manage services and prices, record payments and handle complaints. Every action is written to the audit trail.',
    panelTitle: 'Visit assignments',
    panelBody:
      'Assign requested visits only to nurses with a current verified licence, availability and no conflicting visit.',
  },
} as const

export default function Overview() {
  const { user } = useAuth()
  const [nextVisit, setNextVisit] = useState<Appointment | null>(null)
  const [visitsLoaded, setVisitsLoaded] = useState(false)

  useEffect(() => {
    if (user?.role !== 'patient') {
      setVisitsLoaded(true)
      return
    }
    api
      .appointments()
      .then((appointments) => {
        setNextVisit(
          appointments.find(
            (item) => item.status === 'confirmed' || item.status === 'requested',
          ) || null,
        )
      })
      .catch(() => undefined)
      .finally(() => setVisitsLoaded(true))
  }, [user?.role])

  if (!user) return null
  const copy = roleCopy[user.role]

  const checks = [
    {
      label: 'Account created',
      detail: 'Your identity and contact details are on file.',
      done: true,
      to: '/app/profile',
    },
    {
      label: 'Second factor',
      detail: user.mfa_enabled
        ? 'Your account is protected with an authenticator app.'
        : user.mfa_required
          ? 'Required for your role. Set it up to unlock your workspace.'
          : 'Add an authenticator app for stronger protection.',
      done: user.mfa_enabled,
      to: '/app/security',
    },
    {
      label: 'Profile complete',
      detail: user.phone
        ? 'We have a mobile number for visit coordination.'
        : 'Add a mobile number so we can coordinate care.',
      done: Boolean(user.phone),
      to: '/app/profile',
    },
  ]

  return (
    <div className="space-y-8">
      <header>
        <div className="flex flex-wrap items-center gap-3">
          <p className="eyebrow">{copy.eyebrow}</p>
          <Badge tone="sage">{user.role === 'patient' ? 'Patient account' : user.role === 'nurse' ? 'Nurse account' : 'Administrator'}</Badge>
        </div>
        <h1 className="mt-3 font-display text-[2.1rem] leading-[1.1] tracking-[-0.02em] text-forest-950 sm:text-[2.6rem]">
          {copy.title}
        </h1>
        <p className="mt-3 max-w-2xl text-[0.95rem] leading-relaxed text-muted">{copy.intro}</p>
      </header>

      <section className="grid gap-4 md:grid-cols-3" aria-label="Account readiness">
        {checks.map((check) => (
          <Link
            key={check.label}
            to={check.to}
            className="group rounded-3xl bg-white p-5 ring-1 ring-forest-950/[0.07] transition hover:shadow-soft"
          >
            <div className="flex items-center justify-between">
              <span
                className={`grid h-9 w-9 place-items-center rounded-full ${
                  check.done ? 'bg-forest-900 text-bone' : 'bg-sage-100 text-forest-700'
                }`}
              >
                {check.done ? <Check className="h-4 w-4" /> : <Shield className="h-4 w-4" />}
              </span>
              <ChevronRight className="h-4 w-4 text-forest-900/25 transition group-hover:translate-x-0.5 group-hover:text-forest-900/50" />
            </div>
            <p className="mt-4 text-[0.68rem] font-semibold uppercase tracking-[0.16em] text-muted">
              {check.label}
            </p>
            <p className="mt-1 text-[0.86rem] leading-relaxed text-forest-950/80">{check.detail}</p>
          </Link>
        ))}
      </section>

      <div className="grid gap-4 lg:grid-cols-[1.35fr_0.65fr]">
        <section className="rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.07] sm:p-7">
          <div className="flex items-start justify-between gap-4">
            <div>
              <p className="eyebrow">{copy.panelTitle}</p>
              <p className="mt-3 max-w-lg text-[0.92rem] leading-relaxed text-muted">
                {copy.panelBody}
              </p>
            </div>
            <span className="grid h-11 w-11 shrink-0 place-items-center rounded-2xl bg-sage-100 text-forest-700">
              <Calendar className="h-5 w-5" />
            </span>
          </div>
          {nextVisit ? (
            <div className="mt-6 rounded-2xl bg-sage-50/70 p-5 ring-1 ring-inset ring-sage-200">
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <Badge tone={nextVisit.status === 'confirmed' ? 'emerald' : 'gold'}>
                      {nextVisit.status_label}
                    </Badge>
                    <span className="font-mono text-[0.68rem] text-muted">
                      {nextVisit.reference}
                    </span>
                  </div>
                  <p className="mt-2 font-display text-xl text-forest-950">
                    {nextVisit.service_name}
                  </p>
                  <p className="mt-1 text-[0.84rem] text-muted">
                    {formatDate(nextVisit.scheduled_date)} · {nextVisit.time_window_label} · for{' '}
                    {nextVisit.recipient.full_name}
                  </p>
                  <p className="mt-1 text-[0.8rem] text-muted">
                    {nextVisit.address_line1} · {nextVisit.area_name}
                  </p>
                </div>
                <p className="font-display text-lg text-forest-950">
                  {formatKes(nextVisit.total_kes)}
                </p>
              </div>
            </div>
          ) : (
            <div className="mt-6 rounded-2xl border border-dashed border-forest-900/15 bg-sage-50/60 px-5 py-7 text-center">
              <p className="font-display text-lg text-forest-950">
                {visitsLoaded ? 'No visits requested yet' : 'Loading your care timeline…'}
              </p>
              <p className="mx-auto mt-1.5 max-w-sm text-[0.84rem] leading-relaxed text-muted">
                Choose a service and a time. You will see every request here, with its status and
                reference.
              </p>
            </div>
          )}
          <div className="mt-5 flex flex-wrap items-center gap-4 text-[0.8rem]">
            {user.role === 'patient' && (
              <>
                <Link to="/app/book" className="inline-flex items-center gap-1.5 font-medium text-forest-800 hover:text-forest-950">
                  Request a visit
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
                <Link to="/app/appointments" className="inline-flex items-center gap-1.5 font-medium text-forest-800 hover:text-forest-950">
                  All appointments
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </>
            )}
            {user.role === 'admin' && (
              <>
                <Link to="/app/admin/assignments" className="inline-flex items-center gap-1.5 font-medium text-forest-800 hover:text-forest-950">
                  Assign requested visits
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
                <Link to="/app/admin/reports" className="inline-flex items-center gap-1.5 font-medium text-forest-800 hover:text-forest-950">
                  Open the operations report
                  <ArrowRight className="h-3.5 w-3.5" />
                </Link>
              </>
            )}
            <Link to="/app/security" className="inline-flex items-center gap-1.5 font-medium text-forest-800 hover:text-forest-950">
              Review account security
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </div>
        </section>

        <div className="space-y-4">
          <section className="rounded-3xl bg-forest-900 p-6 text-bone">
            <div className="flex items-center gap-2.5">
              <Lock className="h-4 w-4 text-sage-300" />
              <p className="text-[0.68rem] font-semibold uppercase tracking-[0.16em] text-sage-300">
                Security status
              </p>
            </div>
            <p className="mt-3 font-display text-[1.55rem] leading-tight">
              {user.mfa_enabled ? 'Second factor active.' : 'Protect your account.'}
            </p>
            <p className="mt-2 text-[0.83rem] leading-relaxed text-bone/60">
              {user.mfa_enabled
                ? 'Your authenticator app adds a second lock to your health records.'
                : 'Add an authenticator app to reduce the risk of unauthorised access.'}
            </p>
            <Link
              to="/app/security"
              className="mt-5 inline-flex items-center gap-2 rounded-full bg-bone px-4 py-2 text-[0.8rem] font-medium text-forest-950 transition hover:bg-white"
            >
              {user.mfa_enabled ? 'Manage security' : 'Set up second factor'}
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
          </section>

          <section className="rounded-3xl border border-amber-200 bg-amber-50/70 p-5">
            <div className="flex items-start gap-3">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-800" />
              <div>
                <p className="text-[0.8rem] font-semibold text-amber-900">Urgent symptoms?</p>
                <p className="mt-1 text-[0.78rem] leading-relaxed text-amber-900/70">
                  Do not use this platform. Call <strong>999</strong> or <strong>112</strong>, or go
                  to the nearest emergency department.
                </p>
              </div>
            </div>
          </section>

          <section className="flex items-center gap-3 rounded-3xl bg-white p-5 ring-1 ring-forest-950/[0.07]">
            <span className="grid h-10 w-10 place-items-center rounded-full bg-sage-100 text-forest-700">
              <UserIcon className="h-4 w-4" />
            </span>
            <div className="min-w-0">
              <p className="truncate text-[0.86rem] font-medium text-forest-950">{user.full_name}</p>
              <p className="truncate text-[0.76rem] text-muted">{user.email}</p>
            </div>
          </section>
        </div>
      </div>
    </div>
  )
}
