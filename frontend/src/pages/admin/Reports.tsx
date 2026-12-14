import { useEffect, useState } from 'react'
import { useAuth } from '../../context/AuthContext'
import { Alert, Badge, PageLoader } from '../../components/ui'
import { api, type AdminReport } from '../../lib/api'
import { formatDateTime, formatKes } from '../../lib/format'

function Stat({
  label,
  value,
  detail,
  dark = false,
}: {
  label: string
  value: string | number
  detail?: string
  dark?: boolean
}) {
  return (
    <div
      className={`rounded-3xl p-5 ${
        dark ? 'bg-forest-900 text-bone' : 'bg-white ring-1 ring-forest-950/[0.07]'
      }`}
    >
      <p
        className={`text-[0.68rem] font-semibold uppercase tracking-[0.14em] ${
          dark ? 'text-sage-300' : 'text-muted'
        }`}
      >
        {label}
      </p>
      <p className={`mt-2 font-display text-[1.9rem] leading-none ${dark ? 'text-bone' : 'text-forest-950'}`}>
        {value}
      </p>
      {detail && (
        <p className={`mt-2 text-[0.78rem] ${dark ? 'text-bone/60' : 'text-muted'}`}>{detail}</p>
      )}
    </div>
  )
}

export default function Reports() {
  const { user } = useAuth()
  const [report, setReport] = useState<AdminReport | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    if (user?.role !== 'admin') return
    api
      .adminReport()
      .then(setReport)
      .catch(() => setError('We could not load the operations report. Refresh the page to try again.'))
  }, [user?.role])

  if (!user) return null
  if (user.role !== 'admin') {
    return (
      <div className="space-y-6">
        <h1 className="font-display text-[2rem] text-forest-950">Reports</h1>
        <Alert variant="info">Only administrators can view operations reports.</Alert>
      </div>
    )
  }

  if (error) {
    return (
      <div className="space-y-6">
        <h1 className="font-display text-[2.1rem] text-forest-950">Operations report</h1>
        <Alert variant="error">{error}</Alert>
      </div>
    )
  }

  if (!report) return <PageLoader label="Building the operations report" />

  return (
    <div className="space-y-7">
      <header>
        <p className="eyebrow">Operations</p>
        <h1 className="mt-2 font-display text-[2.1rem] leading-[1.08] tracking-[-0.02em] text-forest-950 sm:text-[2.5rem]">
          Operations report
        </h1>
        <p className="mt-2 text-[0.86rem] text-muted">
          Generated {formatDateTime(report.generated_at)}. Figures cover the live database.
        </p>
      </header>

      <section className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4" aria-label="Visits">
        <Stat
          label="Waiting for a nurse"
          value={report.appointments.unassigned}
          detail={`${report.appointments.requested} requested in total`}
          dark
        />
        <Stat
          label="Confirmed"
          value={report.appointments.confirmed}
          detail={`${report.appointments.upcoming_visits} visits in the next 7 days`}
        />
        <Stat
          label="Completed"
          value={report.appointments.completed}
          detail={`${report.appointments.missed} not completed`}
        />
        <Stat
          label="Today"
          value={report.appointments.today}
          detail={`${report.appointments.cancelled} cancelled overall`}
        />
      </section>

      <section className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4" aria-label="Nurses and money">
        <Stat
          label="Verified nurses"
          value={report.nurses.verified}
          detail={`${report.nurses.total} nurse accounts`}
        />
        <Stat
          label="Verification queue"
          value={report.nurses.pending_credentials}
          detail={`${report.nurses.pending_verification} profiles await approval`}
        />
        <Stat label="Open complaints" value={report.complaints.open} detail={`${report.complaints.resolved} resolved`} />
        <Stat
          label="Net received"
          value={formatKes(report.money.net_kes)}
          detail={`${formatKes(report.money.refunded_kes)} refunded`}
        />
      </section>

      <div className="grid gap-4 lg:grid-cols-2">
        <section className="rounded-3xl bg-white p-5 ring-1 ring-forest-950/[0.07] sm:p-6">
          <h2 className="font-display text-xl text-forest-950">Coverage by area</h2>
          <p className="mt-1 text-[0.82rem] text-muted">All-time bookings and active visits per area.</p>
          {report.areas.length === 0 ? (
            <p className="mt-4 text-[0.86rem] text-muted">No service areas defined.</p>
          ) : (
            <ul className="mt-4 space-y-2">
              {report.areas.map((area) => (
                <li
                  key={area.name}
                  className="flex items-center justify-between gap-3 rounded-xl bg-sage-50/70 px-3 py-2 text-[0.84rem] text-forest-900"
                >
                  <span className="flex min-w-0 items-center gap-2">
                    <span className="truncate">{area.name}</span>
                    {!area.is_active && <Badge tone="muted">Paused</Badge>}
                  </span>
                  <span className="shrink-0 text-muted">
                    {area.active_count} active · {area.booking_count} total
                  </span>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="rounded-3xl bg-white p-5 ring-1 ring-forest-950/[0.07] sm:p-6">
          <h2 className="font-display text-xl text-forest-950">Nurse workload</h2>
          <p className="mt-1 text-[0.82rem] text-muted">Completed visits in the last 30 days.</p>
          {report.nurse_load.length === 0 ? (
            <p className="mt-4 text-[0.86rem] text-muted">No completed visits in this period.</p>
          ) : (
            <ul className="mt-4 space-y-2">
              {report.nurse_load.map((row) => (
                <li
                  key={row.nurse__full_name}
                  className="flex items-center justify-between gap-3 rounded-xl bg-sage-50/70 px-3 py-2 text-[0.84rem] text-forest-900"
                >
                  <span className="truncate">{row.nurse__full_name}</span>
                  <span className="shrink-0 text-muted">{row.completed} visits</span>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  )
}
