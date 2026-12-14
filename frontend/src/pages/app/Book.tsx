import { useEffect, useMemo, useState, type FormEvent } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import { Alert, Button, EmptyState, Input, Spinner } from '../../components/ui'
import { AlertTriangle, ArrowRight, Calendar, Check, Clock, MapPin, Shield, UserIcon } from '../../components/icons'
import {
  api,
  ApiError,
  type Availability,
  type CareRecipient,
  type Service,
  type ServiceArea,
} from '../../lib/api'
import { formatDate, formatKes } from '../../lib/format'

interface BookingForm {
  service: string
  recipientId: string
  areaId: string
  addressLine1: string
  addressLine2: string
  addressInstructions: string
  contactPhone: string
  latitude: string
  longitude: string
  scheduledDate: string
  timeWindow: string
  notes: string
  consentCare: boolean
  consentShare: boolean
}

const emptyForm: BookingForm = {
  service: '',
  recipientId: '',
  areaId: '',
  addressLine1: '',
  addressLine2: '',
  addressInstructions: '',
  contactPhone: '',
  latitude: '',
  longitude: '',
  scheduledDate: '',
  timeWindow: '',
  notes: '',
  consentCare: false,
  consentShare: false,
}

export default function Book() {
  const { user } = useAuth()
  const [params] = useSearchParams()
  const preselected = params.get('service') || ''

  const [services, setServices] = useState<Service[]>([])
  const [areas, setAreas] = useState<ServiceArea[]>([])
  const [recipients, setRecipients] = useState<CareRecipient[]>([])
  const [availability, setAvailability] = useState<Availability | null>(null)
  const [form, setForm] = useState<BookingForm>(emptyForm)
  const [loading, setLoading] = useState(true)
  const [loadError, setLoadError] = useState('')
  const [error, setError] = useState('')
  const [fields, setFields] = useState<Record<string, string>>({})
  const [submitting, setSubmitting] = useState(false)
  const [locating, setLocating] = useState(false)
  const [locationError, setLocationError] = useState('')
  const [confirmed, setConfirmed] = useState<Awaited<ReturnType<typeof api.createAppointment>> | null>(null)

  useEffect(() => {
    if (!user || user.role !== 'patient') {
      setLoading(false)
      return
    }
    Promise.all([api.services(), api.serviceAreas(), api.recipients(), api.availability()])
      .then(([serviceList, areaList, recipientList, availabilityData]) => {
        setServices(serviceList)
        setAreas(areaList)
        setRecipients(recipientList)
        setAvailability(availabilityData)
        const selfRecipient = recipientList.find((item) => item.is_self) || recipientList[0]
        const chosenService =
          serviceList.find((item) => item.slug === preselected)?.slug || serviceList[0]?.slug || ''
        const day = availabilityData.days[0]
        setForm((current) => ({
          ...current,
          service: chosenService,
          recipientId: selfRecipient?.id || '',
          areaId: '',
          contactPhone: current.contactPhone || user.phone || '',
          scheduledDate: day?.date || '',
          timeWindow: day?.windows[0]?.key || '',
        }))
      })
      .catch((caught) => {
        setLoadError(
          caught instanceof ApiError
            ? caught.message
            : 'We could not load the booking form. Refresh the page to try again.',
        )
      })
      .finally(() => setLoading(false))
  }, [user, preselected])

  const selectedService = useMemo(
    () => services.find((item) => item.slug === form.service),
    [services, form.service],
  )
  const selectedArea = useMemo(
    () => areas.find((item) => item.id === form.areaId),
    [areas, form.areaId],
  )
  const selectedDay = useMemo(
    () => availability?.days.find((day) => day.date === form.scheduledDate),
    [availability, form.scheduledDate],
  )
  const selectedRecipient = useMemo(
    () => recipients.find((item) => item.id === form.recipientId),
    [recipients, form.recipientId],
  )

  const total = selectedService
    ? Number(selectedService.price_kes) + Number(selectedArea?.delivery_fee_kes || 0)
    : 0

  function update<K extends keyof BookingForm>(key: K, value: BookingForm[K]) {
    setForm((current) => ({ ...current, [key]: value }))
  }

  function chooseDate(date: string) {
    const day = availability?.days.find((item) => item.date === date)
    setForm((current) => ({
      ...current,
      scheduledDate: date,
      timeWindow: day?.windows[0]?.key || '',
    }))
  }

  function captureLocation() {
    setLocationError('')
    if (!navigator.geolocation) {
      setLocationError('This browser cannot share a location. The address is still enough.')
      return
    }
    setLocating(true)
    navigator.geolocation.getCurrentPosition(
      (position) => {
        update('latitude', position.coords.latitude.toFixed(6))
        update('longitude', position.coords.longitude.toFixed(6))
        setLocating(false)
      },
      () => {
        setLocationError('We could not read your location. Check the browser permission.')
        setLocating(false)
      },
      { enableHighAccuracy: true, timeout: 10000, maximumAge: 60000 },
    )
  }

  async function handleSubmit(event: FormEvent) {
    event.preventDefault()
    setError('')
    setFields({})
    if (!form.areaId) {
      setFields({ area_id: 'Choose the service area for this address.' })
      return
    }
    if (!form.consentCare || !form.consentShare) {
      setError('Please confirm both consent statements before booking.')
      return
    }
    setSubmitting(true)
    try {
      const appointment = await api.createAppointment({
        service: form.service,
        recipient_id: form.recipientId,
        area_id: form.areaId,
        address_line1: form.addressLine1,
        address_line2: form.addressLine2,
        address_instructions: form.addressInstructions,
        latitude: form.latitude || null,
        longitude: form.longitude || null,
        contact_phone: form.contactPhone,
        scheduled_date: form.scheduledDate,
        time_window: form.timeWindow,
        patient_notes: form.notes,
        consent_to_care: form.consentCare,
        consent_to_share: form.consentShare,
      })
      setConfirmed(appointment)
      window.scrollTo({ top: 0, behavior: 'smooth' })
    } catch (caught) {
      if (caught instanceof ApiError) {
        setError(caught.message)
        setFields(caught.fields)
      } else {
        setError('We could not record the booking. Check your connection and try again.')
      }
    } finally {
      setSubmitting(false)
    }
  }

  if (!user) return null
  if (user.role !== 'patient') {
    return (
      <div className="space-y-6">
        <h1 className="font-display text-[2rem] text-forest-950">Book care</h1>
        <Alert variant="info">
          Booking is available on patient accounts. Nurses and administrators manage visits
          through their own workspaces.
        </Alert>
      </div>
    )
  }

  if (confirmed) {
    return (
      <div className="mx-auto max-w-2xl space-y-6">
        <div className="rounded-[2rem] bg-white p-7 text-center ring-1 ring-forest-950/[0.07] sm:p-10">
          <span className="mx-auto grid h-14 w-14 place-items-center rounded-full bg-sage-100 text-forest-800">
            <Check className="h-7 w-7" />
          </span>
          <p className="mt-5 eyebrow justify-center">Visit requested</p>
          <h1 className="mt-2 font-display text-[2rem] leading-tight text-forest-950">
            Your care request is recorded.
          </h1>
          <p className="mt-3 text-[0.9rem] leading-relaxed text-muted">
            Keep the reference below. The visit is not yet confirmed. Our nurse team will review
            the request and confirm the schedule.
          </p>
          <div className="mt-6 rounded-2xl bg-forest-950 px-5 py-4 text-left text-bone">
            <p className="text-[0.62rem] font-semibold uppercase tracking-[0.18em] text-sage-300">
              Booking reference
            </p>
            <p className="mt-1 font-mono text-lg tracking-wide">{confirmed.reference}</p>
          </div>
          <dl className="mt-5 grid gap-3 text-left text-[0.86rem] sm:grid-cols-2">
            <div className="rounded-xl bg-sage-50 px-4 py-3">
              <dt className="text-[0.7rem] uppercase tracking-[0.12em] text-muted">Service</dt>
              <dd className="mt-0.5 font-medium text-forest-950">{confirmed.service_name}</dd>
            </div>
            <div className="rounded-xl bg-sage-50 px-4 py-3">
              <dt className="text-[0.7rem] uppercase tracking-[0.12em] text-muted">Visit</dt>
              <dd className="mt-0.5 font-medium text-forest-950">
                {formatDate(confirmed.scheduled_date)} · {confirmed.time_window_label}
              </dd>
            </div>
            <div className="rounded-xl bg-sage-50 px-4 py-3">
              <dt className="text-[0.7rem] uppercase tracking-[0.12em] text-muted">For</dt>
              <dd className="mt-0.5 font-medium text-forest-950">{confirmed.recipient.full_name}</dd>
            </div>
            <div className="rounded-xl bg-sage-50 px-4 py-3">
              <dt className="text-[0.7rem] uppercase tracking-[0.12em] text-muted">Visit total</dt>
              <dd className="mt-0.5 font-medium text-forest-950">{formatKes(confirmed.total_kes)}</dd>
            </div>
          </dl>
          <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:justify-center">
            <Link
              to="/app/appointments"
              className="inline-flex h-11 items-center justify-center rounded-full bg-forest-900 px-5 text-[0.88rem] font-medium text-bone hover:bg-forest-800"
            >
              View my appointments
              <ArrowRight className="ml-2 h-4 w-4" />
            </Link>
            <button
              type="button"
              className="inline-flex h-11 items-center justify-center rounded-full bg-white px-5 text-[0.88rem] font-medium text-forest-900 ring-1 ring-inset ring-forest-900/15 hover:bg-forest-50"
              onClick={() => {
                setConfirmed(null)
                setForm((current) => ({ ...current, notes: '', consentCare: false, consentShare: false }))
              }}
            >
              Book another visit
            </button>
          </div>
        </div>
        <Button variant="ghost" onClick={() => window.location.assign('/app')} className="mx-auto">
          Back to overview
        </Button>
      </div>
    )
  }

  if (loading) {
    return (
      <div className="flex items-center gap-3 py-16 text-sm text-muted">
        <Spinner className="h-5 w-5" /> Preparing the booking form…
      </div>
    )
  }

  if (loadError) {
    return (
      <div className="space-y-4">
        <h1 className="font-display text-[2rem] text-forest-950">Book care</h1>
        <Alert variant="error">{loadError}</Alert>
        <Button onClick={() => window.location.reload()} variant="secondary">
          Try again
        </Button>
      </div>
    )
  }

  if (services.length === 0 || areas.length === 0) {
    return (
      <div className="space-y-6">
        <h1 className="font-display text-[2rem] text-forest-950">Book care</h1>
        <EmptyState
          title="Bookings are not open yet"
          description="Our service catalogue and Nairobi coverage are being finalised. Please check back shortly."
        />
      </div>
    )
  }

  if (recipients.length === 0) {
    return (
      <EmptyState
        title="Add the person receiving care"
        description="Add a care recipient before requesting a visit."
        action={<Link to="/app/care-circle" className="link-quiet">Open care circle</Link>}
      />
    )
  }

  const noSlots = !availability || availability.days.length === 0

  return (
    <form onSubmit={handleSubmit} className="space-y-6">
      <header>
        <p className="eyebrow">Request a home visit</p>
        <h1 className="mt-2 font-display text-[2.1rem] leading-[1.08] tracking-[-0.02em] text-forest-950 sm:text-[2.5rem]">
          Book care at home
        </h1>
        <p className="mt-2 max-w-2xl text-[0.92rem] leading-relaxed text-muted">
          Choose the care, the person and a time. We show the full price before you confirm.
        </p>
      </header>

      {error && <Alert variant="error">{error}</Alert>}

      <div className="grid gap-6 lg:grid-cols-[1.5fr_0.9fr] lg:items-start">
        <div className="min-w-0 space-y-5">
          <section className="rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.07]">
            <StepTitle number="1" title="Choose the care" />
            <div className="mt-4 grid gap-2.5">
              {services.map((service) => (
                <label
                  key={service.id}
                  className={`flex cursor-pointer items-start justify-between gap-4 rounded-2xl border p-4 transition ${
                    form.service === service.slug
                      ? 'border-forest-700 bg-forest-50/60 ring-1 ring-forest-700'
                      : 'border-forest-900/10 hover:border-forest-900/25'
                  }`}
                >
                  <span className="flex min-w-0 items-start gap-3">
                    <input
                      type="radio"
                      name="service"
                      value={service.slug}
                      checked={form.service === service.slug}
                      onChange={() => update('service', service.slug)}
                      className="mt-1 h-4 w-4 accent-forest-800"
                    />
                    <span className="min-w-0">
                      <span className="block text-[0.9rem] font-medium text-forest-950">
                        {service.name}
                      </span>
                      <span className="mt-0.5 block text-[0.78rem] leading-relaxed text-muted">
                        {service.summary}
                      </span>
                      <span className="mt-1 inline-flex items-center gap-1 text-[0.72rem] text-muted">
                        <Clock className="h-3 w-3" /> {service.duration_minutes} min
                      </span>
                    </span>
                  </span>
                  <span className="shrink-0 text-[0.86rem] font-semibold text-forest-950">
                    {formatKes(service.price_kes)}
                  </span>
                </label>
              ))}
            </div>
          </section>

          <section className="rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.07]">
            <StepTitle number="2" title="Who is the visit for?" />
            <div className="mt-4 grid gap-2.5 sm:grid-cols-2">
              {recipients.map((recipient) => (
                <label
                  key={recipient.id}
                  className={`flex cursor-pointer items-start gap-3 rounded-2xl border p-4 transition ${
                    form.recipientId === recipient.id
                      ? 'border-forest-700 bg-forest-50/60 ring-1 ring-forest-700'
                      : 'border-forest-900/10 hover:border-forest-900/25'
                  }`}
                >
                  <input
                    type="radio"
                    name="recipient"
                    checked={form.recipientId === recipient.id}
                    onChange={() => update('recipientId', recipient.id)}
                    className="mt-1 h-4 w-4 accent-forest-800"
                  />
                  <span>
                    <span className="block text-[0.88rem] font-medium text-forest-950">
                      {recipient.full_name}
                    </span>
                    <span className="text-[0.75rem] text-muted">
                      {recipient.is_self ? 'You' : recipient.relationship_label}
                    </span>
                  </span>
                </label>
              ))}
            </div>
            <Link
              to="/app/care-circle"
              className="mt-3 inline-flex items-center gap-1.5 text-[0.8rem] font-medium text-forest-700 hover:text-forest-950"
            >
              Add or manage people in your care circle
              <ArrowRight className="h-3.5 w-3.5" />
            </Link>
            {fields.recipient_id && (
              <p className="mt-2 text-[0.8rem] text-red-700">{fields.recipient_id}</p>
            )}
          </section>

          <section className="rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.07]">
            <StepTitle number="3" title="Where should the nurse come?" />
            <div className="mt-4 grid gap-4">
              <div>
                <label htmlFor="area" className="field-label">Service area</label>
                <select
                  id="area"
                  className="field-input"
                  value={form.areaId}
                  onChange={(event) => update('areaId', event.target.value)}
                  required
                >
                  <option value="">Select the service area</option>
                  {areas.map((area) => (
                    <option key={area.id} value={area.id}>
                      {area.name}
                      {Number(area.delivery_fee_kes) > 0
                        ? ` · ${formatKes(area.delivery_fee_kes)} travel`
                        : ' · no travel fee'}
                    </option>
                  ))}
                </select>
              </div>
              <Input
                label="Street address"
                placeholder="Building, street, house or apartment number"
                value={form.addressLine1}
                onChange={(event) => update('addressLine1', event.target.value)}
                error={fields.address_line1}
                autoComplete="street-address"
                required
              />
              <Input
                label="Landmark or extra directions (optional)"
                placeholder="Gate colour, floor, nearby landmark"
                value={form.addressLine2}
                onChange={(event) => update('addressLine2', event.target.value)}
                error={fields.address_line2}
              />
              <Input
                label="Access instructions (optional)"
                placeholder="How to enter, parking, who will meet the nurse"
                value={form.addressInstructions}
                onChange={(event) => update('addressInstructions', event.target.value)}
                error={fields.address_instructions}
              />
              <div className="rounded-2xl border border-forest-900/10 p-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="text-[0.84rem] font-medium text-forest-950">
                      Pin the exact entrance (optional)
                    </p>
                    <p className="mt-1 text-[0.76rem] leading-relaxed text-muted">
                      A pin helps the nurse find the gate on the first try. The address above is
                      still needed.
                    </p>
                  </div>
                  <Button
                    type="button"
                    variant="secondary"
                    size="sm"
                    loading={locating}
                    onClick={captureLocation}
                  >
                    <MapPin className="h-4 w-4" />
                    {form.latitude ? 'Update my pin' : 'Use my location'}
                  </Button>
                </div>
                {form.latitude && form.longitude && (
                  <p className="mt-2 text-[0.76rem] text-forest-800">
                    Pin captured: {form.latitude}, {form.longitude}
                  </p>
                )}
                {locationError && (
                  <p className="mt-2 text-[0.78rem] text-red-700">{locationError}</p>
                )}
                {fields.area_id && (
                  <p className="mt-2 text-[0.78rem] text-red-700">{fields.area_id}</p>
                )}
              </div>
              <Input
                label="Contact phone for this visit"
                type="tel"
                value={form.contactPhone}
                onChange={(event) => update('contactPhone', event.target.value)}
                error={fields.contact_phone}
                hint="The nurse will call this number on arrival."
                required
              />
            </div>
          </section>

          <section className="rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.07]">
            <StepTitle number="4" title="Choose a time" />
            {noSlots ? (
              <div className="mt-4">
                <Alert variant="info">
                  No visit windows are open right now. Please try again later.
                </Alert>
              </div>
            ) : (
              <>
                <p className="mt-3 text-[0.78rem] text-muted">Select a day</p>
                <div className="no-scrollbar -mx-1 mt-2 flex gap-2 overflow-x-auto px-1 pb-1">
                  {availability?.days.map((day) => (
                    <button
                      key={day.date}
                      type="button"
                      onClick={() => chooseDate(day.date)}
                      className={`min-w-[5.4rem] rounded-2xl border px-3 py-2.5 text-center transition ${
                        form.scheduledDate === day.date
                          ? 'border-forest-800 bg-forest-900 text-bone'
                          : 'border-forest-900/10 bg-white text-forest-950 hover:border-forest-900/30'
                      }`}
                    >
                      <span className="block text-[0.65rem] uppercase tracking-[0.1em] opacity-70">
                        {day.weekday.slice(0, 3)}
                      </span>
                      <span className="mt-0.5 block font-display text-lg leading-none">
                        {Number(day.date.slice(8, 10))}
                      </span>
                      <span className="mt-0.5 block text-[0.62rem] opacity-70">
                        {new Date(`${day.date}T00:00:00`).toLocaleDateString('en-GB', {
                          month: 'short',
                        })}
                      </span>
                    </button>
                  ))}
                </div>
                <p className="mt-4 text-[0.78rem] text-muted">Select a window</p>
                <div className="mt-2 flex flex-wrap gap-2">
                  {selectedDay?.windows.map((window) => (
                    <button
                      key={window.key}
                      type="button"
                      onClick={() => update('timeWindow', window.key)}
                      className={`rounded-full border px-4 py-2 text-[0.8rem] transition ${
                        form.timeWindow === window.key
                          ? 'border-forest-800 bg-forest-900 text-bone'
                          : 'border-forest-900/10 bg-white text-forest-900 hover:border-forest-900/30'
                      }`}
                    >
                      {window.label} · {window.start}–{window.end}
                    </button>
                  ))}
                </div>
                {(fields.scheduled_date || fields.time_window) && (
                  <p className="mt-2 text-[0.8rem] text-red-700">
                    {fields.scheduled_date || fields.time_window}
                  </p>
                )}
                <p className="mt-3 flex items-center gap-1.5 text-[0.72rem] text-muted">
                  <Clock className="h-3.5 w-3.5" /> We need at least 4 hours notice. No Sunday visits.
                </p>
              </>
            )}
          </section>

          <section className="rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.07]">
            <StepTitle number="5" title="Anything the nurse should know?" />
            <label htmlFor="notes" className="field-label mt-4">
              Notes for this visit (optional)
            </label>
            <textarea
              id="notes"
              className="field-input min-h-[100px] resize-y"
              maxLength={1000}
              placeholder="For example: medication list is on the kitchen table. Please do not discuss care in front of visitors."
              value={form.notes}
              onChange={(event) => update('notes', event.target.value)}
            />
            <p className="mt-1.5 text-[0.75rem] text-muted">
              Do not send emergency information here. Call 999 or 112 for emergencies.
            </p>
          </section>
        </div>

        <aside className="min-w-0 space-y-4 lg:sticky lg:top-6">
          <section className="rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.07]">
            <p className="eyebrow">Price summary</p>
            <div className="mt-4 space-y-2.5 text-[0.86rem]">
              <div className="flex items-center justify-between gap-3">
                <span className="text-muted">{selectedService?.name || 'Choose a service'}</span>
                <span className="font-medium text-forest-950">
                  {selectedService ? formatKes(selectedService.price_kes) : '—'}
                </span>
              </div>
              <div className="flex items-center justify-between gap-3">
                <span className="text-muted">Travel · {selectedArea?.name || 'Area'}</span>
                <span className="font-medium text-forest-950">
                  {selectedArea ? formatKes(selectedArea.delivery_fee_kes) : '—'}
                </span>
              </div>
              <div className="flex items-center justify-between gap-3 border-t border-forest-900/[0.08] pt-3">
                <span className="font-medium text-forest-950">Total</span>
                <span className="font-display text-xl text-forest-950">{formatKes(total)}</span>
              </div>
            </div>
            <div className="mt-4 space-y-2 rounded-2xl bg-sage-50 px-4 py-3 text-[0.78rem] leading-relaxed text-forest-900/80">
              <p className="flex items-start gap-2">
                <Calendar className="mt-0.5 h-4 w-4 shrink-0" />
                {selectedDay
                  ? `${formatDate(form.scheduledDate)} · ${selectedDay.windows.find((w) => w.key === form.timeWindow)?.label || ''}`
                  : 'Choose a visit time'}
              </p>
              <p className="flex items-start gap-2">
                <UserIcon className="mt-0.5 h-4 w-4 shrink-0" />
                {selectedRecipient?.full_name || 'Choose who the visit is for'}
              </p>
              <p className="flex items-start gap-2">
                <MapPin className="mt-0.5 h-4 w-4 shrink-0" />
                {selectedArea?.name || 'Choose an area'}
              </p>
            </div>

            <div className="mt-5 space-y-3">
              <label className="flex cursor-pointer items-start gap-2.5 text-[0.78rem] leading-relaxed text-forest-950/85">
                <input
                  type="checkbox"
                  checked={form.consentCare}
                  onChange={(event) => update('consentCare', event.target.checked)}
                  className="mt-0.5 h-4 w-4 shrink-0 rounded border-forest-900/25 accent-forest-800"
                />
                <span>
                  I am authorised to arrange care for this person, and I confirm their consent.
                </span>
              </label>
              <label className="flex cursor-pointer items-start gap-2.5 text-[0.78rem] leading-relaxed text-forest-950/85">
                <input
                  type="checkbox"
                  checked={form.consentShare}
                  onChange={(event) => update('consentShare', event.target.checked)}
                  className="mt-0.5 h-4 w-4 shrink-0 rounded border-forest-900/25 accent-forest-800"
                />
                <span>
                  I consent to relevant care details being shared with the nurse assigned to this
                  visit.
                </span>
              </label>
              {(fields.consent_to_care || fields.consent_to_share) && (
                <p className="text-[0.8rem] text-red-700">
                  {fields.consent_to_care || fields.consent_to_share}
                </p>
              )}
            </div>

            <Button type="submit" size="lg" className="mt-5 w-full" loading={submitting}>
              Request this visit
            </Button>
            <p className="mt-3 flex items-start gap-2 text-[0.72rem] leading-relaxed text-muted">
              <Shield className="mt-0.5 h-3.5 w-3.5 shrink-0" />
              No payment is taken yet. M-Pesa payment will be enabled before our launch.
            </p>
          </section>

          <div className="rounded-2xl border border-amber-200 bg-amber-50/70 p-4">
            <div className="flex gap-3">
              <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-800" />
              <p className="text-[0.76rem] leading-relaxed text-amber-900/80">
                For chest pain, breathing difficulty, severe bleeding or a sick newborn, call
                <strong> 999</strong> or <strong>112</strong>. Do not wait for a home visit.
              </p>
            </div>
          </div>
        </aside>
      </div>
    </form>
  )
}

function StepTitle({ number, title }: { number: string; title: string }) {
  return (
    <div className="flex items-center gap-3">
      <span className="grid h-7 w-7 place-items-center rounded-full bg-forest-900 text-[0.7rem] font-semibold text-bone">
        {number}
      </span>
      <h2 className="font-display text-xl text-forest-950">{title}</h2>
    </div>
  )
}
