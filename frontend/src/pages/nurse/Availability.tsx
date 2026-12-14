import { useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../../context/AuthContext'
import { Alert, Button, Spinner } from '../../components/ui'
import { Calendar, Clock, Shield } from '../../components/icons'
import { api, ApiError, type AvailabilitySlot, type NurseTimeOff } from '../../lib/api'
import { formatDate } from '../../lib/format'

const weekdays = [
  { value: 0, label: 'Monday' },
  { value: 1, label: 'Tuesday' },
  { value: 2, label: 'Wednesday' },
  { value: 3, label: 'Thursday' },
  { value: 4, label: 'Friday' },
  { value: 5, label: 'Saturday' },
]

interface Row {
  weekday: number
  enabled: boolean
  start: string
  end: string
}

function rowsFrom(slots: AvailabilitySlot[]): Row[] {
  return weekdays.map((day) => {
    const slot = slots.find((item) => item.weekday === day.value)
    return {
      weekday: day.value,
      enabled: Boolean(slot),
      start: slot?.start_time || '08:00',
      end: slot?.end_time || '17:00',
    }
  })
}

export default function NurseAvailability() {
  const { user } = useAuth()
  const [rows, setRows] = useState<Row[]>(rowsFrom([]))
  const [timeOff, setTimeOff] = useState<NurseTimeOff[]>([])
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [saved, setSaved] = useState(false)
  const [leave, setLeave] = useState({ start_date: '', end_date: '', reason: '' })
  const [leaveError, setLeaveError] = useState('')
  const [leaveSaving, setLeaveSaving] = useState(false)

  useEffect(() => {
    if (user?.role !== 'nurse') {
      setLoading(false)
      return
    }
    Promise.all([api.nurseAvailability(), api.nurseTimeOff()])
      .then(([slots, leaves]) => {
        setRows(rowsFrom(slots))
        setTimeOff(leaves)
      })
      .catch(() => setError('We could not load your availability. Refresh the page to try again.'))
      .finally(() => setLoading(false))
  }, [user?.role])

  if (!user) return null
  if (user.role !== 'nurse') {
    return (
      <div className="space-y-6">
        <h1 className="font-display text-[2rem] text-forest-950">Availability</h1>
        <Alert variant="info">This workspace is for nurse accounts.</Alert>
      </div>
    )
  }

  function update(weekday: number, key: 'enabled' | 'start' | 'end', value: string | boolean) {
    setRows((current) =>
      current.map((row) => (row.weekday === weekday ? { ...row, [key]: value } : row)),
    )
    setSaved(false)
  }

  async function saveAvailability() {
    setError('')
    setSaved(false)
    const slots = rows.filter((row) => row.enabled)
    for (const slot of slots) {
      if (slot.end <= slot.start) {
        setError(`The end time for ${weekdays.find((day) => day.value === slot.weekday)?.label} must be after the start time.`)
        return
      }
    }
    setSaving(true)
    try {
      const updated = await api.updateNurseAvailability(
        slots.map((slot) => ({
          weekday: slot.weekday,
          start_time: slot.start,
          end_time: slot.end,
        })),
      )
      setRows(rowsFrom(updated))
      setSaved(true)
    } catch (caught) {
      setError(caught instanceof ApiError ? caught.message : 'Could not save availability. Try again.')
    } finally {
      setSaving(false)
    }
  }

  async function addLeave(event: FormEvent) {
    event.preventDefault()
    setLeaveError('')
    if (!leave.start_date || !leave.end_date) {
      setLeaveError('Choose the first and last day of your time off.')
      return
    }
    setLeaveSaving(true)
    try {
      const created = await api.addNurseTimeOff({
        start_date: leave.start_date,
        end_date: leave.end_date,
        reason: leave.reason.trim(),
      })
      setTimeOff((current) => [created, ...current])
      setLeave({ start_date: '', end_date: '', reason: '' })
    } catch (caught) {
      setLeaveError(caught instanceof ApiError ? caught.message : 'Could not add time off. Try again.')
    } finally {
      setLeaveSaving(false)
    }
  }

  async function removeLeave(id: string) {
    try {
      await api.deleteNurseTimeOff(id)
      setTimeOff((current) => current.filter((item) => item.id !== id))
    } catch {
      setLeaveError('Could not remove that time off. Try again.')
    }
  }

  return (
    <div className="space-y-6">
      <header>
        <p className="eyebrow">Schedule management</p>
        <h1 className="mt-2 font-display text-[2.1rem] leading-[1.08] tracking-[-0.02em] text-forest-950 sm:text-[2.5rem]">
          Availability
        </h1>
        <p className="mt-2 max-w-2xl text-[0.92rem] leading-relaxed text-muted">
          Set the windows when you can take home visits. Administrators only assign visits inside
          these windows and outside your time off.
        </p>
      </header>

      {loading ? (
        <div className="flex items-center gap-3 py-10 text-sm text-muted">
          <Spinner className="h-5 w-5" /> Loading your availability…
        </div>
      ) : (
        <>
          <section className="rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.07]">
            <div className="flex items-center gap-2">
              <Calendar className="h-4 w-4 text-forest-700" />
              <h2 className="font-display text-xl text-forest-950">Weekly windows</h2>
            </div>
            <p className="mt-1 text-[0.82rem] text-muted">
              Sunday visits are not offered. Each window must not overlap another on the same day.
            </p>
            {error && <Alert variant="error" className="mt-4">{error}</Alert>}
            {saved && <Alert variant="success" className="mt-4">Availability saved.</Alert>}

            <div className="mt-4 divide-y divide-forest-900/[0.07]">
              {rows.map((row) => (
                <div
                  key={row.weekday}
                  className="flex flex-wrap items-center gap-3 py-3 sm:flex-nowrap"
                >
                  <label className="flex w-36 cursor-pointer items-center gap-2 text-[0.86rem] font-medium text-forest-950">
                    <input
                      type="checkbox"
                      checked={row.enabled}
                      onChange={(event) => update(row.weekday, 'enabled', event.target.checked)}
                      className="h-4 w-4 rounded border-forest-900/25 accent-forest-800"
                    />
                    {weekdays.find((day) => day.value === row.weekday)?.label}
                  </label>
                  <div className="flex items-center gap-2">
                    <input
                      type="time"
                      aria-label={`Start time for ${weekdays.find((day) => day.value === row.weekday)?.label}`}
                      className="field-input w-32 py-2 text-[0.84rem]"
                      value={row.start}
                      disabled={!row.enabled}
                      onChange={(event) => update(row.weekday, 'start', event.target.value)}
                    />
                    <span className="text-[0.78rem] text-muted">to</span>
                    <input
                      type="time"
                      aria-label={`End time for ${weekdays.find((day) => day.value === row.weekday)?.label}`}
                      className="field-input w-32 py-2 text-[0.84rem]"
                      value={row.end}
                      disabled={!row.enabled}
                      onChange={(event) => update(row.weekday, 'end', event.target.value)}
                    />
                  </div>
                </div>
              ))}
            </div>
            <Button type="button" className="mt-4" loading={saving} onClick={() => void saveAvailability()}>
              Save availability
            </Button>
          </section>

          <section className="rounded-3xl bg-white p-6 ring-1 ring-forest-950/[0.07]">
            <div className="flex items-center gap-2">
              <Clock className="h-4 w-4 text-forest-700" />
              <h2 className="font-display text-xl text-forest-950">Time off</h2>
            </div>
            <p className="mt-1 text-[0.82rem] text-muted">
              Block dates when you cannot take visits. Existing assignments are not cancelled
              automatically.
            </p>
            {leaveError && <Alert variant="error" className="mt-4">{leaveError}</Alert>}
            <form onSubmit={addLeave} className="mt-4 grid gap-3 sm:grid-cols-[1fr_1fr_1.4fr_auto] sm:items-end">
              <div>
                <label htmlFor="leave-start" className="field-label">From</label>
                <input
                  id="leave-start"
                  type="date"
                  className="field-input py-2 text-[0.84rem]"
                  value={leave.start_date}
                  onChange={(event) => setLeave((current) => ({ ...current, start_date: event.target.value }))}
                  required
                />
              </div>
              <div>
                <label htmlFor="leave-end" className="field-label">To</label>
                <input
                  id="leave-end"
                  type="date"
                  className="field-input py-2 text-[0.84rem]"
                  value={leave.end_date}
                  onChange={(event) => setLeave((current) => ({ ...current, end_date: event.target.value }))}
                  required
                />
              </div>
              <div>
                <label htmlFor="leave-reason" className="field-label">Reason (optional)</label>
                <input
                  id="leave-reason"
                  className="field-input py-2 text-[0.84rem]"
                  value={leave.reason}
                  onChange={(event) => setLeave((current) => ({ ...current, reason: event.target.value }))}
                  maxLength={200}
                />
              </div>
              <Button type="submit" variant="secondary" loading={leaveSaving}>
                Add time off
              </Button>
            </form>

            {timeOff.length === 0 ? (
              <p className="mt-4 text-[0.82rem] text-muted">No time off recorded.</p>
            ) : (
              <div className="mt-4 divide-y divide-forest-900/[0.07]">
                {timeOff.map((item) => (
                  <div key={item.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
                    <div>
                      <p className="text-[0.84rem] font-medium text-forest-950">
                        {formatDate(item.start_date)} – {formatDate(item.end_date)}
                      </p>
                      {item.reason && <p className="text-[0.75rem] text-muted">{item.reason}</p>}
                    </div>
                    <button
                      type="button"
                      className="text-[0.76rem] text-muted underline underline-offset-2 hover:text-red-700"
                      onClick={() => void removeLeave(item.id)}
                    >
                      Remove
                    </button>
                  </div>
                ))}
              </div>
            )}
          </section>

          <div className="rounded-2xl border border-forest-900/10 bg-sage-50/60 p-4 text-[0.78rem] leading-relaxed text-muted">
            <p className="flex items-start gap-2">
              <Shield className="mt-0.5 h-4 w-4 shrink-0 text-forest-700" />
              Availability is checked again when an administrator assigns a visit. Keep it current
              and add time off before you travel or take leave.
            </p>
            <Link to="/app/nurse/profile" className="mt-2 inline-block font-medium text-forest-800 underline underline-offset-2">
              Review your professional profile
            </Link>
          </div>
        </>
      )}
    </div>
  )
}
