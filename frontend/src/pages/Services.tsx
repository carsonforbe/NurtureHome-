import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import SiteFooter from '../components/SiteFooter'
import SiteHeader from '../components/SiteHeader'
import { Alert, Badge, ButtonLink, EmptyState, Spinner } from '../components/ui'
import { ArrowRight, Check, Clock, MapPin, Shield } from '../components/icons'
import { api, ApiError, type Service, type ServiceArea } from '../lib/api'
import { formatKes } from '../lib/format'

export default function Services() {
  const [services, setServices] = useState<Service[] | null>(null)
  const [areas, setAreas] = useState<ServiceArea[]>([])
  const [error, setError] = useState('')

  useEffect(() => {
    Promise.all([api.services(), api.serviceAreas()])
      .then(([serviceList, areaList]) => {
        setServices(serviceList)
        setAreas(areaList)
      })
      .catch((caught) => {
        setError(
          caught instanceof ApiError
            ? caught.message
            : 'We could not load the service catalogue. Refresh the page to try again.',
        )
      })
  }, [])

  return (
    <div className="min-h-screen bg-bone">
      <SiteHeader />
      <main>
        <section className="relative overflow-hidden border-b border-forest-950/[0.06]">
          <div
            className="pointer-events-none absolute inset-0"
            style={{
              backgroundImage:
                'radial-gradient(circle at 82% 10%, rgba(18,166,184,0.13), transparent 38%), radial-gradient(circle at 10% 70%, rgba(199,161,90,0.07), transparent 32%)',
            }}
          />
          <div className="container-mn relative py-14 sm:py-20">
            <Badge tone="sage">Nairobi · Home visits</Badge>
            <h1 className="mt-5 max-w-3xl text-balance font-display text-[2.6rem] leading-[1.02] tracking-[-0.03em] text-forest-950 sm:text-[3.6rem]">
              Nursing care, with clear prices.
            </h1>
            <p className="mt-5 max-w-xl text-[0.98rem] leading-relaxed text-muted">
              Every visit is delivered by a qualified nurse. The price below is the professional
              visit fee. Your area may add a small travel fee, shown before you confirm.
            </p>
            <div className="mt-7 flex flex-wrap gap-x-6 gap-y-3 text-[0.82rem] text-forest-900/75">
              {['No hidden charges', 'Consent before care', 'Records kept private'].map((item) => (
                <span key={item} className="inline-flex items-center gap-2">
                  <Check className="h-4 w-4 text-forest-600" /> {item}
                </span>
              ))}
            </div>
          </div>
        </section>

        <section className="py-14 lg:py-20">
          <div className="container-mn">
            {error && <Alert variant="error">{error}</Alert>}
            {!services && !error && (
              <div className="flex items-center gap-3 py-10 text-sm text-muted">
                <Spinner className="h-5 w-5" /> Loading services and prices…
              </div>
            )}
            {services && services.length === 0 && (
              <EmptyState
                title="The catalogue is being prepared"
                description="Our nursing services and prices will appear here shortly."
                action={<ButtonLink to="/register">Create an account</ButtonLink>}
              />
            )}
            {services && services.length > 0 && (
              <div className="grid gap-4 md:grid-cols-2">
                {services.map((service) => (
                  <article
                    key={service.id}
                    className="group flex flex-col rounded-[1.75rem] bg-white p-6 ring-1 ring-forest-950/[0.07] transition hover:shadow-soft sm:p-7"
                  >
                    <div className="flex items-start justify-between gap-4">
                      <div>
                        <p className="text-[0.68rem] font-semibold uppercase tracking-[0.16em] text-forest-600">
                          {service.category_label}
                        </p>
                        <h2 className="mt-2 font-display text-[1.45rem] leading-tight text-forest-950">
                          {service.name}
                        </h2>
                      </div>
                      <div className="shrink-0 rounded-2xl bg-sage-50 px-3 py-2 text-right ring-1 ring-inset ring-sage-200">
                        <p className="text-[0.6rem] font-semibold uppercase tracking-[0.13em] text-muted">
                          Visit fee
                        </p>
                        <p className="text-[0.95rem] font-semibold text-forest-950">
                          {formatKes(service.price_kes)}
                        </p>
                      </div>
                    </div>
                    <p className="mt-3 text-[0.88rem] leading-relaxed text-muted">
                      {service.summary}
                    </p>
                    <div className="mt-4 flex flex-wrap items-center gap-4 text-[0.76rem] text-muted">
                      <span className="inline-flex items-center gap-1.5">
                        <Clock className="h-3.5 w-3.5 text-forest-600" />
                        {service.duration_minutes} minutes
                      </span>
                      <span className="inline-flex items-center gap-1.5">
                        <Shield className="h-3.5 w-3.5 text-forest-600" />
                        Qualified nurse
                      </span>
                    </div>
                    {service.preparation && (
                      <p className="mt-4 rounded-xl bg-sage-50/70 px-3.5 py-2.5 text-[0.78rem] leading-relaxed text-forest-900/75">
                        <span className="font-semibold text-forest-900">Prepare: </span>
                        {service.preparation}
                      </p>
                    )}
                    <div className="mt-5 flex items-center justify-between border-t border-forest-900/[0.07] pt-4">
                      <Link
                        to={`/app/book?service=${service.slug}`}
                        className="inline-flex items-center gap-1.5 text-[0.84rem] font-semibold text-forest-800 hover:text-forest-950"
                      >
                        Book this visit
                        <ArrowRight className="h-3.5 w-3.5" />
                      </Link>
                      <span className="text-[0.72rem] text-muted">Nurse-led · At home</span>
                    </div>
                  </article>
                ))}
              </div>
            )}

            <div className="mt-12 rounded-3xl border border-forest-900/10 bg-white p-6 sm:p-8">
              <div className="flex flex-wrap items-start justify-between gap-4">
                <div>
                  <p className="eyebrow">Service coverage</p>
                  <h2 className="mt-2 font-display text-2xl text-forest-950">
                    We come to these Nairobi areas.
                  </h2>
                  <p className="mt-2 max-w-lg text-[0.86rem] leading-relaxed text-muted">
                    Travel fees depend on the area and are shown before you confirm a booking. If
                    your area is missing, contact us before booking.
                  </p>
                </div>
                <MapPin className="h-6 w-6 text-forest-600" />
              </div>
              <div className="mt-5 flex flex-wrap gap-2">
                {areas.map((area) => (
                  <span
                    key={area.id}
                    className="rounded-full bg-sage-50 px-3.5 py-1.5 text-[0.8rem] text-forest-900 ring-1 ring-inset ring-sage-200"
                  >
                    {area.name}
                    {Number(area.delivery_fee_kes) > 0 && (
                      <span className="text-muted"> · {formatKes(area.delivery_fee_kes)} travel</span>
                    )}
                  </span>
                ))}
              </div>
            </div>
          </div>
        </section>
      </main>
      <SiteFooter />
    </div>
  )
}
