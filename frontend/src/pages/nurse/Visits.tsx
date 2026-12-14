import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import { Alert, Badge, EmptyState, Spinner } from '../../components/ui'
import { ArrowRight, Calendar, Clock, MapPin } from '../../components/icons'
import { api, type NurseVisitSummary } from '../../lib/api'
import { formatDate } from '../../lib/format'
import { visitTone } from './Today'

export default function NurseVisits() {
  const { user } = useAuth()
  const [visits, setVisits] = useState<NurseVisitSummary[] | null>(null)
  const [error, setError] = useState('')

  useEffect(() => {
    if (user?.role !== 'nurse') return
    api
      .nurseVisits()
      .then(setVisits)
      .catch(() => setError('We could not load your visits. Refresh the page to try again.'))
  }, [user?.role])

  const { active, history } = useMemo(() => {
    const list = visits || []
    return {
      active: list.filter((visit) =>
        ['scheduled', 'en_route', 'in_progress'].includes(visit.status),
      ),
      history: list.filter((visit) => ['completed', 'missed'].includes(visit.status)),
    }
  }, [visits])

  if (!user) return null
  if (user.role !== 'nurse') {
    return (
      <div className="space-y-6">
        <h1 className="font-display text-[2rem] text-forest-950">Visits</h1>
        <Alert variant="info">This workspace is for nurse accounts.</Alert>
      </div>
    )
  }

  return (
    <div className="space-y-7">
      <header>
        <p className="eyebrow">Your caseload</p>
        <h1 className="mt-2 font-display text-[2.1rem] leading-[1.08] tracking-[-0.02em] text-forest-950 sm:text-[2.5rem]">
          Visits
        </h1>
        <p className="mt-2 max-w-xl text-[0.92rem] leading-relaxed text-muted">
          Open a visit to see the authorised patient summary, record consent and document care.
        </p>
      </header>

      {error && <Alert variant="error">{error}</Alert>}

      {!visits && !error && (
        <div className="flex items-center gap-3 py-10 text-sm text-muted">
          <Spinner className="h-5 w-5" /> Loading your visits…
        </div>
      )}

      {visits && visits.length === 0 && (
        <EmptyState
          title="No visits assigned yet"
          description="When an administrator assigns a requested visit, it will appear here with the patient summary."
        />
      )}

      {active.length > 0 && (
        <section>
          <h2 className="text-[0.7rem] font-semibold uppercase tracking-[0.18em] text-muted">
            Active
          </h2>
          <div className="mt-3 space-y-3">
            {active.map((visit) => (
              <VisitCard key={visit.id} visit={visit} />
            ))}
          </div>
        </section>
      )}

      {history.length > 0 && (
        <section>
          <h2 className="text-[0.7rem] font-semibold uppercase tracking-[0.18em] text-muted">
            Closed visits
          </h2>
          <div className="mt-3 space-y-2">
            {history.map((visit) => (
              <Link
                key={visit.id}
                to={`/app/nurse/visits/${visit.reference}`}
                className="flex flex-wrap items-center justify-between gap-3 rounded-2xl bg-white/70 px-4 py-3 ring-1 ring-forest-950/[0.06] hover:bg-white"
              >
                <div>
                  <p className="text-[0.85rem] font-medium text-forest-950">
                    {visit.recipient_name} · {visit.service_name}
                  </p>
                  <p className="text-[0.74rem] text-muted">
                    {formatDate(visit.scheduled_date)} · {visit.reference}
                  </p>
                </div>
                <Badge tone={visitTone(visit.status)}>{visit.status_label}</Badge>
              </Link>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}

function VisitCard({ visit }: { visit: NurseVisitSummary }) {
  return (
    <Link
      to={`/app/nurse/visits/${visit.reference}`}
      className="block rounded-3xl bg-white p-5 ring-1 ring-forest-950/[0.07] transition hover:ring-forest-900/20"
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={visitTone(visit.status)}>{visit.status_label}</Badge>
            <span className="font-mono text-[0.7rem] text-muted">{visit.reference}</span>
          </div>
          <h3 className="mt-2 font-display text-xl text-forest-950">{visit.recipient_name}</h3>
          <p className="text-[0.82rem] text-muted">{visit.service_name}</p>
        </div>
        <span className="inline-flex items-center gap-1.5 text-[0.8rem] font-medium text-forest-800">
          Open visit <ArrowRight className="h-3.5 w-3.5" />
        </span>
      </div>
      <div className="mt-4 grid gap-2 rounded-2xl bg-sage-50/80 p-4 text-[0.8rem] text-forest-900/85 sm:grid-cols-2">
        <p className="flex items-start gap-2">
          <Calendar className="mt-0.5 h-4 w-4 shrink-0 text-forest-600" />
          {formatDate(visit.scheduled_date)}
        </p>
        <p className="flex items-start gap-2">
          <Clock className="mt-0.5 h-4 w-4 shrink-0 text-forest-600" />
          {visit.time_window_label}
        </p>
        <p className="flex items-start gap-2 sm:col-span-2">
          <MapPin className="mt-0.5 h-4 w-4 shrink-0 text-forest-600" />
          {visit.address_line1} · {visit.area_name}
        </p>
      </div>
    </Link>
  )
}
