import { useEffect, useState } from 'react'
import { useAuth } from '../../context/AuthContext'
import { Alert, Badge, Button, EmptyState, Spinner } from '../../components/ui'
import { api, ApiError, type AdminArea, type AdminService } from '../../lib/api'
import { formatKes } from '../../lib/format'

const categories = [
  ['nursing', 'Home nursing'],
  ['maternal', 'Maternal and newborn'],
  ['elderly', 'Elderly support'],
  ['wound', 'Wound care'],
  ['chronic', 'Chronic condition support'],
  ['wellness', 'Health checks'],
] as const

export default function Services() {
  const { user } = useAuth()
  const [services, setServices] = useState<AdminService[] | null>(null)
  const [areas, setAreas] = useState<AdminArea[] | null>(null)
  const [prices, setPrices] = useState<Record<string, string>>({})
  const [fees, setFees] = useState<Record<string, string>>({})
  const [error, setError] = useState('')
  const [actionError, setActionError] = useState('')
  const [notice, setNotice] = useState('')
  const [busy, setBusy] = useState('')
  const [newService, setNewService] = useState({
    name: '',
    category: 'nursing',
    summary: '',
    description: '',
    duration_minutes: '60',
    price_kes: '',
  })
  const [newArea, setNewArea] = useState({ name: '', sub_county: '', delivery_fee_kes: '0' })

  function load() {
    return Promise.all([api.adminServices(), api.adminAreas()])
      .then(([serviceList, areaList]) => {
        setServices(serviceList)
        setAreas(areaList)
      })
      .catch(() => setError('We could not load the catalogue. Refresh the page to try again.'))
  }

  useEffect(() => {
    if (user?.role !== 'admin') return
    void load()
  }, [user?.role])

  if (!user) return null
  if (user.role !== 'admin') {
    return (
      <div className="space-y-6">
        <h1 className="font-display text-[2rem] text-forest-950">Services</h1>
        <Alert variant="info">Only administrators can change services and prices.</Alert>
      </div>
    )
  }

  async function saveService(service: AdminService, body: Partial<AdminService>) {
    setBusy(service.id)
    setActionError('')
    try {
      const updated = await api.updateService(service.id, body)
      setServices((current) =>
        (current || []).map((item) => (item.id === updated.id ? updated : item)),
      )
      setNotice(`${updated.name} saved. Existing bookings keep their original price.`)
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught.message : 'Could not save this service.')
    } finally {
      setBusy('')
    }
  }

  async function saveArea(area: AdminArea, body: Partial<AdminArea>) {
    setBusy(area.id)
    setActionError('')
    try {
      const updated = await api.updateArea(area.id, body)
      setAreas((current) => (current || []).map((item) => (item.id === updated.id ? updated : item)))
      setNotice(`${updated.name} saved.`)
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught.message : 'Could not save this area.')
    } finally {
      setBusy('')
    }
  }

  async function createService(event: React.FormEvent) {
    event.preventDefault()
    setBusy('new-service')
    setActionError('')
    try {
      const created = await api.createService({
        ...newService,
        duration_minutes: Number(newService.duration_minutes),
      })
      setServices((current) => [...(current || []), created])
      setNotice(`${created.name} added to the catalogue.`)
      setNewService({
        name: '',
        category: 'nursing',
        summary: '',
        description: '',
        duration_minutes: '60',
        price_kes: '',
      })
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught.message : 'Could not add this service.')
    } finally {
      setBusy('')
    }
  }

  async function createArea(event: React.FormEvent) {
    event.preventDefault()
    setBusy('new-area')
    setActionError('')
    try {
      const created = await api.createArea(newArea)
      setAreas((current) => [...(current || []), created])
      setNotice(`${created.name} is now a service area.`)
      setNewArea({ name: '', sub_county: '', delivery_fee_kes: '0' })
    } catch (caught) {
      setActionError(caught instanceof ApiError ? caught.message : 'Could not add this area.')
    } finally {
      setBusy('')
    }
  }

  return (
    <div className="space-y-7">
      <header>
        <p className="eyebrow">Operations</p>
        <h1 className="mt-2 font-display text-[2.1rem] leading-[1.08] tracking-[-0.02em] text-forest-950 sm:text-[2.5rem]">
          Services and prices
        </h1>
        <p className="mt-2 max-w-2xl text-[0.92rem] leading-relaxed text-muted">
          Change a price, pause a service, or add a covered area. Bookings keep the price that was
          agreed when the patient requested care.
        </p>
      </header>

      {error && <Alert variant="error">{error}</Alert>}
      {actionError && <Alert variant="error">{actionError}</Alert>}
      {notice && <Alert variant="success">{notice}</Alert>}

      <section className="space-y-3">
        <h2 className="font-display text-xl text-forest-950">Catalogue</h2>
        {!services && !error && (
          <div className="flex items-center gap-3 py-6 text-sm text-muted">
            <Spinner className="h-5 w-5" /> Loading services…
          </div>
        )}
        {services && services.length === 0 && (
          <EmptyState title="No services" description="Add the first service below." />
        )}
        {(services || []).map((service) => (
          <article key={service.id} className="rounded-3xl bg-white p-5 ring-1 ring-forest-950/[0.07]">
            <div className="flex flex-wrap items-start justify-between gap-3">
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <Badge tone={service.is_active ? 'sage' : 'muted'}>
                    {service.is_active ? 'Live' : 'Paused'}
                  </Badge>
                  <Badge tone="muted">{service.category_label}</Badge>
                  <span className="text-[0.74rem] text-muted">{service.booking_count} bookings</span>
                </div>
                <h3 className="mt-2 font-display text-lg text-forest-950">{service.name}</h3>
                <p className="max-w-xl text-[0.82rem] text-muted">{service.summary}</p>
                <p className="mt-1 text-[0.78rem] text-muted">
                  {service.duration_minutes} minutes · currently {formatKes(service.price_kes)}
                </p>
              </div>
              <div className="flex w-full max-w-sm flex-wrap items-end gap-2">
                <input
                  className="field-input min-w-0 flex-1 py-2 text-[0.84rem]"
                  aria-label={`Price for ${service.name}`}
                  inputMode="decimal"
                  placeholder={service.price_kes}
                  value={prices[service.id] ?? ''}
                  onChange={(event) =>
                    setPrices((current) => ({ ...current, [service.id]: event.target.value }))
                  }
                />
                <Button
                  size="sm"
                  loading={busy === service.id}
                  disabled={!prices[service.id]}
                  onClick={() => void saveService(service, { price_kes: prices[service.id] })}
                >
                  Save price
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  loading={busy === service.id}
                  onClick={() => void saveService(service, { is_active: !service.is_active })}
                >
                  {service.is_active ? 'Pause' : 'Publish'}
                </Button>
              </div>
            </div>
          </article>
        ))}

        <form
          className="grid gap-3 rounded-3xl border border-dashed border-forest-900/15 p-5 sm:grid-cols-2"
          onSubmit={createService}
        >
          <h3 className="font-display text-lg text-forest-950 sm:col-span-2">Add a service</h3>
          <input
            className="field-input py-2.5 text-[0.86rem]"
            placeholder="Service name"
            aria-label="Service name"
            required
            value={newService.name}
            onChange={(event) => setNewService({ ...newService, name: event.target.value })}
          />
          <select
            className="field-input py-2.5 text-[0.86rem]"
            aria-label="Service category"
            value={newService.category}
            onChange={(event) => setNewService({ ...newService, category: event.target.value })}
          >
            {categories.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
          <input
            className="field-input py-2.5 text-[0.86rem]"
            placeholder="Price in KES"
            aria-label="Price in KES"
            inputMode="decimal"
            required
            value={newService.price_kes}
            onChange={(event) => setNewService({ ...newService, price_kes: event.target.value })}
          />
          <input
            className="field-input py-2.5 text-[0.86rem]"
            placeholder="Duration in minutes"
            aria-label="Duration in minutes"
            inputMode="numeric"
            required
            value={newService.duration_minutes}
            onChange={(event) =>
              setNewService({ ...newService, duration_minutes: event.target.value })
            }
          />
          <input
            className="field-input py-2.5 text-[0.86rem] sm:col-span-2"
            placeholder="One-line summary"
            aria-label="Summary"
            required
            value={newService.summary}
            onChange={(event) => setNewService({ ...newService, summary: event.target.value })}
          />
          <textarea
            className="field-input min-h-[5rem] py-2.5 text-[0.86rem] sm:col-span-2"
            placeholder="Full description"
            aria-label="Description"
            required
            value={newService.description}
            onChange={(event) => setNewService({ ...newService, description: event.target.value })}
          />
          <div className="sm:col-span-2">
            <Button type="submit" size="sm" loading={busy === 'new-service'}>
              Add service
            </Button>
          </div>
        </form>
      </section>

      <section className="space-y-3">
        <h2 className="font-display text-xl text-forest-950">Service areas</h2>
        {areas && areas.length === 0 && (
          <EmptyState title="No areas" description="Add the first covered neighbourhood below." />
        )}
        <div className="grid gap-3 sm:grid-cols-2">
          {(areas || []).map((area) => (
            <article key={area.id} className="rounded-2xl bg-white p-4 ring-1 ring-forest-950/[0.07]">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="font-display text-base text-forest-950">{area.name}</p>
                  <p className="text-[0.76rem] text-muted">
                    {area.sub_county || 'No sub-county'} · {area.booking_count} bookings
                  </p>
                </div>
                <Badge tone={area.is_active ? 'sage' : 'muted'}>
                  {area.is_active ? 'Live' : 'Paused'}
                </Badge>
              </div>
              <div className="mt-3 flex flex-wrap items-center gap-2">
                <input
                  className="field-input min-w-0 flex-1 py-2 text-[0.82rem]"
                  aria-label={`Delivery fee for ${area.name}`}
                  inputMode="decimal"
                  placeholder={area.delivery_fee_kes}
                  value={fees[area.id] ?? ''}
                  onChange={(event) =>
                    setFees((current) => ({ ...current, [area.id]: event.target.value }))
                  }
                />
                <Button
                  size="sm"
                  variant="secondary"
                  loading={busy === area.id}
                  disabled={!fees[area.id]}
                  onClick={() => void saveArea(area, { delivery_fee_kes: fees[area.id] })}
                >
                  Save fee
                </Button>
                <Button
                  size="sm"
                  variant="ghost"
                  loading={busy === area.id}
                  onClick={() => void saveArea(area, { is_active: !area.is_active })}
                >
                  {area.is_active ? 'Pause' : 'Publish'}
                </Button>
              </div>
            </article>
          ))}
        </div>

        <form
          className="grid gap-3 rounded-3xl border border-dashed border-forest-900/15 p-5 sm:grid-cols-4"
          onSubmit={createArea}
        >
          <input
            className="field-input py-2.5 text-[0.86rem]"
            placeholder="Area name"
            aria-label="Area name"
            required
            value={newArea.name}
            onChange={(event) => setNewArea({ ...newArea, name: event.target.value })}
          />
          <input
            className="field-input py-2.5 text-[0.86rem]"
            placeholder="Sub-county"
            aria-label="Sub-county"
            value={newArea.sub_county}
            onChange={(event) => setNewArea({ ...newArea, sub_county: event.target.value })}
          />
          <input
            className="field-input py-2.5 text-[0.86rem]"
            placeholder="Delivery fee"
            aria-label="Delivery fee"
            inputMode="decimal"
            value={newArea.delivery_fee_kes}
            onChange={(event) => setNewArea({ ...newArea, delivery_fee_kes: event.target.value })}
          />
          <Button type="submit" size="sm" loading={busy === 'new-area'}>
            Add area
          </Button>
        </form>
      </section>
    </div>
  )
}
