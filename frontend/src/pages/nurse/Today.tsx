import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import { Alert, Badge, EmptyState, Spinner } from '../../components/ui'
import { ArrowRight, Calendar, Clock, MapPin, Shield, UserIcon } from '../../components/icons'
import { api, type NurseSchedule } from '../../lib/api'
import { formatDate } from '../../lib/format'

function localToday() {
  return new Date().toLocaleDateString('en-CA')
}

export function visitTone(status: string): 'sage' | 'gold' | 'emerald' | 'muted' {
  if (status === 'in_progress') return 'emerald'
  if (status === 'en_route') return 'sage'
  if (status === 'scheduled') return 'gold'
  return 'muted'
}

export default function NurseToday() {
  const { user } = useAuth()
  const [schedule, setSchedule] = useState<NurseSchedule | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    if (user?.role !== 'nurse') return
    api
      .nurseSchedule()
      .then(setSchedule)
      .catch(() => setError('We could not load your schedule. Refresh the page to try again.'))
  }, [user?.role])

  if (!user) return null
  if (user.role !== 'nurse') {
    return (
      <div className="space-y-6">
        <h1 className="font-display text-[2rem] text-forest-950">Nurse workspace</h1>
        <Alert variant="info">This workspace is for nurse accounts.</Alert>
      </div>
    )
  }

  const today = localToday()
  const visits = schedule?.visits || []
  const todayVisits = visits.filter((visit) => visit.scheduled_date === today)
  const active = visits.filter((visit) =>
    ['scheduled', 'en_route', 'in_progress'].includes(visit.status),
  )
  const completed = visits.filter((visit) => visit.status === 'completed')

  return (
    <div className="space-y-7">
      <header className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <p className="eyebrow">Nurse workspace</p>
          <h1 className="mt-2 font-display text-[2.1rem] leading-[1.08] tracking-[-0.02em] text-forest-950 sm:text-[2.5rem]">
            Good to see you, {user.full_name.split(' ')[0]}.
          </h1>
          <p className="mt-2 max-w-xl text-[0.92rem] leading-relaxed text-muted">
            Your visits, availability and professional record in one private place.
          </p>
        </div>
        <Link
          to="/app/nurse/visits"
          className="inline-flex h-11 items-center justify-center rounded-full bg-forest-900 px-5 text-[0.88rem] font-medium text-bone hover:bg-forest-800"
        >
          All visits
          <ArrowRight className="ml-2 h-4 w-4" />
        </Link>
      </header>

      {error && <Alert variant="error">{error}</Alert>}

      {schedule && !schedule.profile.is_assignable && (
        <div className="rounded-3xl border border-amber-200 bg-amber-50/70 p-5">
          <div className="flex gap-3">
            <Shield className="mt-0.5 h-5 w-5 shrink-0 text-amber-800" />
            <div>
              <p className="text-[0.9rem] font-semibold text-amber-950">
                You cannot receive assignments yet
              </p>
              <p className="mt-1 text-[0.82rem] leading-relaxed text-amber-900/80">
                {schedule.profile.assignability_reason} Complete your professional profile and
                credentials, then ask an administrator to verify them.
              </p>
              <div className="mt-3 flex flex-wrap gap-3 text-[0.8rem] font-medium">
                <Link to="/app/nurse/profile" className="text-forest-800 underline underline-offset-2">
                  Professional profile
                </Link>
                <Link to="/app/nurse/availability" className="text-forest-800 underline underline-offset-2">
                  Availability
                </Link>
              </div>
            </div>
          </div>
        </div>
      )}

      {!schedule && !error && (
        <div className="flex items-center gap-3 py-10 text-sm text-muted">
          <Spinner className="h-5 w-5" /> Loading your schedule…
        </div>
      )}

      {schedule && (
        <>
          <div className="grid gap-3 sm:grid-cols-3">
            <Stat label="Today" value={todayVisits.length} hint="Visits in your schedule" />
            <Stat label="Active" value={active.length} hint="Scheduled or in progress" />
            <Stat label="Completed" value={completed.length} hint="In the next 7 days" />
          </div>

          <section>
            <div className="flex items-center justify-between gap-3">
              <h2 className="text-[0.7rem] font-semibold uppercase tracking-[0.18em] text-muted">
                Today · {formatDate(today)}
              </h2>
              <Link to="/app/nurse/availability" className="text-[0.78rem] font-medium text-forest-700">
                Manage availability
              </Link>
            </div>
            {todayVisits.length === 0 ? (
              <div className="mt-3">
                <EmptyState
                  title="No visits today"
                  description="New assignments will appear here. Keep your availability up to date so the care team can plan."
                  action={
                    <Link
                      to="/app/nurse/visits"
                      className="inline-flex h-10 items-center rounded-full bg-forest-900 px-4 text-[0.82rem] font-medium text-bone"
                    >
                      View upcoming visits
                    </Link>
                  }
                />
              </div>
            ) : (
              <div className="mt-3 space-y-3">
                {todayVisits.map((visit) => (
                  <Link
                    key={visit.id}
                    to={`/app/nurse/visits/${visit.reference}`}
                    className="block rounded-3xl bg-white p-5 ring-1 ring-forest-950/[0.07] transition hover:ring-forest-900/20"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-3">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <Badge tone={visitTone(visit.status)}>{visit.status_label}</Badge>
                          <span className="font-mono text-[0.7rem] text-muted">{visit.reference}</span>
                        </div>
                        <h3 className="mt-2 font-display text-xl text-forest-950">
                          {visit.recipient_name}
                        </h3>
                        <p className="text-[0.82rem] text-muted">{visit.service_name}</p>
                      </div>
                      <div className="text-right text-[0.8rem] text-forest-900">
                        <p className="flex items-center justify-end gap-1.5">
                          <Clock className="h-3.5 w-3.5" /> {visit.time_window_label}
                        </p>
                        <p className="mt-1 flex items-center justify-end gap-1.5 text-muted">
                          <MapPin className="h-3.5 w-3.5" /> {visit.area_name}
                        </p>
                      </div>
                    </div>
                  </Link>
                ))}
              </div>
            )}
          </section>

          <section>
            <h2 className="text-[0.7rem] font-semibold uppercase tracking-[0.18em] text-muted">
              Next 7 days
            </h2>
            {active.length === 0 ? (
              <p className="mt-3 rounded-2xl bg-white/70 px-4 py-4 text-[0.84rem] text-muted ring-1 ring-forest-950/[0.06]">
                No active visits in the next 7 days.
              </p>
            ) : (
              <div className="mt-3 divide-y divide-forest-900/[0.07] overflow-hidden rounded-2xl bg-white ring-1 ring-forest-950/[0.07]">
                {active.map((visit) => (
                  <Link
                    key={visit.id}
                    to={`/app/nurse/visits/${visit.reference}`}
                    className="flex flex-wrap items-center justify-between gap-3 px-4 py-3.5 transition hover:bg-sage-50/60"
                  >
                    <div className="flex items-center gap-3">
                      <Calendar className="h-4 w-4 text-forest-600" />
                      <div>
                        <p className="text-[0.85rem] font-medium text-forest-950">
                          {visit.recipient_name} · {visit.service_name}
                        </p>
                        <p className="text-[0.74rem] text-muted">
                          {formatDate(visit.scheduled_date)} · {visit.time_window_label}
                        </p>
                      </div>
                    </div>
                    <Badge tone={visitTone(visit.status)}>{visit.status_label}</Badge>
                  </Link>
                ))}
              </div>
            )}
          </section>

          <div className="grid gap-3 sm:grid-cols-2">
            <Link
              to="/app/nurse/profile"
              className="flex items-center gap-3 rounded-2xl bg-white p-4 ring-1 ring-forest-950/[0.07] hover:ring-forest-900/20"
            >
              <span className="grid h-10 w-10 place-items-center rounded-full bg-sage-100 text-forest-700">
                <UserIcon className="h-5 w-5" />
              </span>
              <span>
                <span className="block text-[0.86rem] font-medium text-forest-950">
                  Professional profile
                </span>
                <span className="text-[0.74rem] text-muted">
                  {schedule.profile.verified ? 'Verified' : 'Verification pending'}
                </span>
              </span>
            </Link>
            <Link
              to="/app/nurse/availability"
              className="flex items-center gap-3 rounded-2xl bg-white p-4 ring-1 ring-forest-950/[0.07] hover:ring-forest-900/20"
            >
              <span className="grid h-10 w-10 place-items-center rounded-full bg-sage-100 text-forest-700">
                <Calendar className="h-5 w-5" />
              </span>
              <span>
                <span className="block text-[0.86rem] font-medium text-forest-950">
                  Weekly availability
                </span>
                <span className="text-[0.74rem] text-muted">
                  {schedule.availability.length} window
                  {schedule.availability.length === 1 ? '' : 's'} set
                </span>
              </span>
            </Link>
          </div>
        </>
      )}
    </div>
  )
}

function Stat({ label, value, hint }: { label: string; value: number; hint: string }) {
  return (
    <div className="rounded-2xl bg-white p-4 ring-1 ring-forest-950/[0.07]">
      <p className="text-[0.68rem] font-semibold uppercase tracking-[0.16em] text-muted">{label}</p>
      <p className="mt-1 font-display text-3xl text-forest-950">{value}</p>
      <p className="mt-0.5 text-[0.72rem] text-muted">{hint}</p>
    </div>
  )
}
