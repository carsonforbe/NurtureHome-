export type Role = 'patient' | 'nurse' | 'admin'

export interface User {
  id: string
  email: string
  full_name: string
  phone: string
  role: Role
  mfa_enabled: boolean
  mfa_required: boolean
  email_verified: boolean
  date_joined: string
}

export interface LoginResult {
  access?: string
  user?: User
  mfa_required: boolean
  setup_required?: boolean
  mfa_token?: string
}

export interface SetupInfo {
  secret: string
  otpauth_uri: string
  issuer: string
  account: string
  digits: number
  period: number
}

export interface ActivateResult {
  recovery_codes: string[]
  mfa_enabled: boolean
  access?: string
  user?: User
}

export interface Service {
  id: string
  name: string
  slug: string
  category: string
  category_label: string
  summary: string
  description: string
  duration_minutes: number
  price_kes: string
  preparation: string
}

export interface ServiceArea {
  id: string
  name: string
  sub_county: string
  delivery_fee_kes: string
  latitude: string | null
  longitude: string | null
  radius_km: string
  has_coverage_zone: boolean
}

export interface CareRecipient {
  id: string
  full_name: string
  relationship: string
  relationship_label: string
  date_of_birth: string | null
  phone: string
  is_self: boolean
  authorisation_note: string
  authorisation_confirmed_at: string | null
  created_at: string
}

export interface PatientProfile {
  date_of_birth: string | null
  preferred_language: string
  emergency_contact_name: string
  emergency_contact_phone: string
}

export interface Appointment {
  reference: string
  status: string
  status_label: string
  service: Service
  service_name: string
  duration_minutes: number
  area: ServiceArea
  area_name: string
  address_line1: string
  address_line2: string
  address_instructions: string
  latitude: string | null
  longitude: string | null
  navigation_url: string
  contact_phone: string
  scheduled_date: string
  time_window: string
  time_window_label: string
  price_kes: string
  delivery_fee_kes: string
  total_kes: string
  patient_notes: string
  recipient: CareRecipient
  nurse_name: string | null
  nurse_phone: string
  office_phone: string
  visit_status: string | null
  visit_status_label: string | null
  consent_confirmed_at: string
  cancellation_reason: string
  cancelled_at: string | null
  created_at: string
}

export interface AvailabilityWindow {
  key: string
  label: string
  start: string
  end: string
  remaining: number
}

export interface AvailabilityDay {
  date: string
  weekday: string
  windows: AvailabilityWindow[]
}

export interface Availability {
  date_from: string
  date_to: string
  capacity_per_window: number
  windows: { key: string; label: string; start: string; end: string }[]
  days: AvailabilityDay[]
}

export interface BookingInput {
  service: string
  recipient_id: string
  area_id: string
  address_line1: string
  address_line2?: string
  address_instructions?: string
  latitude?: string | null
  longitude?: string | null
  contact_phone: string
  scheduled_date: string
  time_window: string
  patient_notes?: string
  consent_to_care: boolean
  consent_to_share: boolean
}

export interface NurseProfile {
  id: string
  full_name: string
  email: string
  registration_number: string
  license_expiry: string | null
  qualifications: string
  specialities: string
  service_ids: string[]
  years_experience: number | null
  bio: string
  is_accepting_visits: boolean
  verified: boolean
  verified_at: string | null
  verification_note: string
  is_assignable: boolean
  assignability_reason: string
  created_at: string
  updated_at: string
}

export interface NurseCredential {
  id: string
  kind: string
  kind_label: string
  title: string
  reference_number: string
  issuer: string
  issued_on: string | null
  expires_on: string | null
  status: 'pending' | 'verified' | 'rejected'
  status_label: string
  review_note: string
  is_current: boolean
  verified_at: string | null
  created_at: string
  updated_at: string
}

export interface AvailabilitySlot {
  id?: string
  weekday: number
  start_time: string
  end_time: string
}

export interface NurseTimeOff {
  id: string
  start_date: string
  end_date: string
  reason: string
  created_at: string
}

export interface NurseVisitSummary {
  id: string
  reference: string
  status: string
  status_label: string
  appointment_status: string
  scheduled_date: string
  time_window: string
  time_window_label: string
  service_name: string
  recipient_name: string
  area_name: string
  address_line1: string
}

export interface NurseSchedule {
  date_from: string
  date_to: string
  profile: NurseProfile
  availability: AvailabilitySlot[]
  time_off: NurseTimeOff[]
  visits: NurseVisitSummary[]
}

export interface Observation {
  id: string
  kind: string
  kind_label: string
  value: string | null
  unit: string
  notes: string
  recorded_at: string
}

export interface VisitConsent {
  id: string
  kind: string
  kind_label: string
  granted: boolean
  method: string
  method_label: string
  granted_by_name: string
  relationship: string
  note: string
  captured_at: string
}

export interface VisitDetail {
  id: string
  status: string
  status_label: string
  started_at: string | null
  completed_at: string | null
  patient_present: boolean | null
  summary: string
  missed_reason: string
  appointment: {
    reference: string
    service_name: string
    duration_minutes: number
    scheduled_date: string
    time_window: string
    time_window_label: string
    area_name: string
    address_line1: string
    address_line2: string
    address_instructions: string
    latitude: string | null
    longitude: string | null
    navigation_url: string
    contact_phone: string
    patient_notes: string
    status: string
    status_label: string
    booking_consent_confirmed_at: string
    booking_consent_version: string
    requested_by: string
  }
  patient: {
    full_name: string
    age: number | null
    relationship_label: string
    phone: string
    is_self: boolean
    authorisation_confirmed: boolean
  }
  observations: Observation[]
  consents: VisitConsent[]
  created_at: string
  updated_at: string
}

export interface OperationsAppointment {
  reference: string
  status: string
  status_label: string
  service_name: string
  recipient_name: string
  owner_name: string
  owner_email: string
  area_name: string
  address_line1: string
  latitude: string | null
  longitude: string | null
  navigation_url: string
  contact_phone: string
  scheduled_date: string
  time_window: string
  time_window_label: string
  total_kes: string
  patient_notes: string
  assigned_nurse_id: string | null
  assigned_nurse_name: string | null
  visit_status: string | null
  visit_status_label: string | null
  created_at: string
}

export interface AdminCustomer {
  id: string
  full_name: string
  email: string
  phone: string
  is_active: boolean
  mfa_enabled: boolean
  date_joined: string
  appointment_count: number
  completed_count: number
  recipient_count: number
  last_appointment_on: string | null
  total_spent_kes: string
}

export interface AdminCredential {
  id: string
  profile_id: string
  nurse_name: string
  nurse_email: string
  kind: string
  kind_label: string
  title: string
  reference_number: string
  issuer: string
  issued_on: string | null
  expires_on: string | null
  status: 'pending' | 'verified' | 'rejected'
  status_label: string
  review_note: string
  is_current: boolean
  verified_at: string | null
  created_at: string
}

export interface AdminDocument {
  id: string
  original_name: string
  content_type: string
  size_bytes: number
  sha256: string
  credential_title: string | null
  download_path: string
  uploaded_at: string
}

export interface AdminNurseDetail extends OperationsNurse {
  qualifications: string
  bio: string
  years_experience: number | null
  credentials: AdminCredential[]
  documents: AdminDocument[]
  availability: { id: string; weekday: number; start_time: string; end_time: string }[]
  time_off: { id: string; start_date: string; end_date: string; reason: string }[]
}

export interface AdminService {
  id: string
  name: string
  slug: string
  category: string
  category_label: string
  summary: string
  description: string
  duration_minutes: number
  price_kes: string
  preparation: string
  clinical_scope: string
  is_active: boolean
  sort_order: number
  booking_count: number
  updated_at: string
}

export interface AdminArea {
  id: string
  name: string
  sub_county: string
  delivery_fee_kes: string
  latitude: string | null
  longitude: string | null
  radius_km: string
  has_coverage_zone: boolean
  is_active: boolean
  notes: string
  booking_count: number
  updated_at: string
}

export interface NotificationPreferences {
  email_enabled: boolean
  sms_enabled: boolean
  visit_reminders: boolean
  appointment_updates: boolean
  sms_available: boolean
  support_phone: string
  updated_at: string
}

export interface OutboundMessage {
  id: string
  channel: 'email' | 'sms'
  channel_label: string
  kind: string
  kind_label: string
  to_address: string
  subject: string
  body: string
  status: 'queued' | 'sent' | 'failed' | 'skipped' | 'suppressed'
  status_label: string
  attempts: number
  last_error: string
  provider: string
  provider_reference: string
  user_name: string | null
  appointment_reference: string | null
  is_retryable: boolean
  next_attempt_at: string | null
  queued_at: string
  sent_at: string | null
}

export interface NurseDocumentMeta {
  id: string
  original_name: string
  content_type: string
  size_bytes: number
  sha256: string
  credential_title: string | null
  download_path: string
  uploaded_at: string
}

export interface MessageTemplate {
  id: string
  key: string
  kind_label: string
  channel: 'email' | 'sms'
  channel_label: string
  subject: string
  body: string
  is_active: boolean
  updated_at: string
}

export interface AdminComplaint {
  id: string
  reference: string
  raised_by_name: string
  raised_by_email: string
  raised_by_phone: string
  appointment: string | null
  appointment_reference: string | null
  category: string
  category_label: string
  subject: string
  details: string
  status: 'new' | 'in_review' | 'resolved' | 'dismissed'
  status_label: string
  resolution_note: string
  resolved_at: string | null
  created_at: string
  updated_at: string
}

export interface AdminPayment {
  id: string
  reference: string
  appointment: string
  appointment_reference: string
  recipient_name: string
  service_name: string
  amount_kes: string
  method: 'cash' | 'bank_transfer' | 'mpesa_manual' | 'pesacore'
  method_label: string
  receipt_number: string
  received_on: string
  status: 'recorded' | 'partially_refunded' | 'refunded'
  status_label: string
  refunded_amount_kes: string
  refund_reason: string
  refunded_at: string | null
  recorded_by_name: string | null
  created_at: string
}

export interface DataRequest {
  id: string
  reference: string
  request_type: 'export' | 'correction' | 'erasure'
  request_type_label: string
  details: string
  status: 'received' | 'in_progress' | 'completed' | 'refused'
  status_label: string
  is_overdue: boolean
  received_at: string
  due_at: string
  completed_at: string | null
  outcome_note: string
}

export interface Paged<T> {
  count: number
  page: number
  page_size: number
  pages: number
  next: number | null
  previous: number | null
  results: T[]
}

export interface GatewayTransaction {
  id: string
  reference: string
  provider: string
  provider_payment_id: string
  appointment_reference: string
  service_name: string
  recipient_name: string
  owner_name: string
  payer_email: string
  payer_phone: string
  amount_kes: string
  currency: string
  status: 'initialized' | 'pending' | 'succeeded' | 'failed' | 'abandoned' | 'partially_refunded' | 'refunded'
  status_label: string
  receipt: string
  channel: string
  gateway_response: string
  failure_reason: string
  authorization_url: string
  refunded_amount_kes: string
  outstanding_kes: string
  is_paid: boolean
  refund_count: number
  initiated_at: string
  paid_at: string | null
  last_checked_at: string | null
  updated_at: string
}

export interface AdminRefund {
  id: string
  amount_kes: string
  reason: string
  status: 'pending' | 'processed' | 'failed'
  status_label: string
  provider_status: string
  provider_reference: string
  failure_reason: string
  created_at: string
  processed_at: string | null
}

export interface NotificationItem {
  id: string
  kind: string
  kind_label: string
  title: string
  body: string
  link: string
  is_read: boolean
  read_at: string | null
  created_at: string
}

export interface NotificationFeed {
  unread: number
  results: NotificationItem[]
  limit: number
}

export interface AdminReport {
  generated_at: string
  appointments: {
    by_status: Record<string, number>
    requested: number
    confirmed: number
    completed: number
    cancelled: number
    missed: number
    unassigned: number
    today: number
    upcoming_visits: number
  }
  nurses: { total: number; verified: number; pending_verification: number; pending_credentials: number }
  complaints: { open: number; resolved: number }
  money: { recorded_kes: string; refunded_kes: string; net_kes: string }
  areas: { name: string; sub_county: string; is_active: boolean; booking_count: number; active_count: number }[]
  nurse_load: { nurse__full_name: string; completed: number }[]
}

export interface OperationsNurse {
  id: string
  user_id: string
  full_name: string
  email: string
  phone: string
  account_active: boolean
  mfa_enabled: boolean
  registration_number: string
  license_expiry: string | null
  specialities: string
  is_accepting_visits: boolean
  verified: boolean
  verified_at: string | null
  verification_note: string
  is_assignable: boolean
  assignability_reason: string
  current_license: { title: string; reference_number: string; expires_on: string | null } | null
  pending_credentials: number
}

export interface Session {
  id: string
  user_agent: string
  ip_address: string | null
  created_at: string
  last_used_at: string
  expires_at: string
  current: boolean
}

const API_BASE = '/api/v1'
let accessToken: string | null = null

export function setAccessToken(token: string | null) {
  accessToken = token
}

export function getAccessToken() {
  return accessToken
}

export class ApiError extends Error {
  status: number
  code: string
  fields: Record<string, string>

  constructor(message: string, status: number, code = 'error', fields: Record<string, string> = {}) {
    super(message)
    this.name = 'ApiError'
    this.status = status
    this.code = code
    this.fields = fields
  }
}

function extractFields(details: unknown): Record<string, string> {
  if (!details || typeof details !== 'object' || Array.isArray(details)) return {}
  const fields: Record<string, string> = {}
  for (const [key, value] of Object.entries(details as Record<string, unknown>)) {
    if (key === 'non_field_errors') continue
    if (typeof value === 'string') fields[key] = value
    else if (Array.isArray(value) && typeof value[0] === 'string') fields[key] = value[0]
    else if (value && typeof value === 'object' && 'detail' in value) {
      fields[key] = String((value as { detail: unknown }).detail)
    }
  }
  return fields
}

interface RequestOptions {
  method?: 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE'
  body?: unknown
  auth?: boolean
  retry?: boolean
}

async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const { method = 'GET', body, auth = true, retry = true } = options
  const headers: Record<string, string> = { 'X-Requested-With': 'XMLHttpRequest' }
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  if (auth && accessToken) headers.Authorization = `Bearer ${accessToken}`

  const response = await fetch(`${API_BASE}${path}`, {
    method,
    headers,
    credentials: 'include',
    body: body === undefined ? undefined : JSON.stringify(body),
  })

  if (response.status === 401 && auth && retry) {
    try {
      const refreshed = await request<{ access: string; user: User }>('/auth/refresh', {
        method: 'POST',
        auth: false,
        retry: false,
      })
      setAccessToken(refreshed.access)
      return await request<T>(path, { ...options, retry: false })
    } catch {
      setAccessToken(null)
    }
  }

  if (response.status === 204) return null as T

  let payload: unknown = null
  try {
    payload = await response.json()
  } catch {
    payload = null
  }

  if (!response.ok) {
    const envelope = (payload as { error?: { code?: string; message?: string; details?: unknown } })?.error
    throw new ApiError(
      envelope?.message || 'Something went wrong. Please try again.',
      response.status,
      envelope?.code || 'error',
      extractFields(envelope?.details),
    )
  }

  return payload as T
}

async function errorFrom(response: Response): Promise<ApiError> {
  let payload: unknown = null
  try {
    payload = await response.json()
  } catch {
    payload = null
  }
  const envelope = (payload as { error?: { code?: string; message?: string; details?: unknown } })
    ?.error
  return new ApiError(
    envelope?.message || 'Something went wrong. Please try again.',
    response.status,
    envelope?.code || 'error',
    extractFields(envelope?.details),
  )
}

async function downloadFile(path: string): Promise<string> {
  const headers: Record<string, string> = { 'X-Requested-With': 'XMLHttpRequest' }
  if (accessToken) headers.Authorization = `Bearer ${accessToken}`
  let response = await fetch(`${API_BASE}${path}`, { headers, credentials: 'include' })
  if (response.status === 401) {
    try {
      const refreshed = await request<{ access: string; user: User }>('/auth/refresh', {
        method: 'POST',
        auth: false,
        retry: false,
      })
      setAccessToken(refreshed.access)
      headers.Authorization = `Bearer ${refreshed.access}`
      response = await fetch(`${API_BASE}${path}`, { headers, credentials: 'include' })
    } catch {
      setAccessToken(null)
    }
  }
  if (!response.ok) throw await errorFrom(response)
  const disposition = response.headers.get('Content-Disposition') || ''
  const match = /filename="([^"]+)"/.exec(disposition)
  const filename = match ? match[1] : 'document.pdf'
  const url = URL.createObjectURL(await response.blob())
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  URL.revokeObjectURL(url)
  return filename
}

export const api = {
  register: (body: {
    email: string
    full_name: string
    phone: string
    password: string
    accepted_terms: boolean
  }) => request<LoginResult>('/auth/register', { method: 'POST', body, auth: false }),

  login: (email: string, password: string) =>
    request<LoginResult>('/auth/login', { method: 'POST', body: { email, password }, auth: false }),

  refresh: () => request<{ access: string; user: User }>('/auth/refresh', { method: 'POST', auth: false }),

  verifyMfa: (mfa_token: string, code: string) =>
    request<LoginResult>('/auth/mfa/verify', { method: 'POST', body: { mfa_token, code }, auth: false }),

  setupMfaWithToken: (mfaToken: string) =>
    fetch(`${API_BASE}/auth/mfa/setup`, {
      method: 'POST',
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
        'X-Requested-With': 'XMLHttpRequest',
        Authorization: `Bearer ${mfaToken}`,
      },
      body: '{}',
    }).then(async (response) => {
      const payload = await response.json()
      if (!response.ok) {
        const envelope = payload?.error
        throw new ApiError(
          envelope?.message || 'Could not start second factor setup.',
          response.status,
          envelope?.code || 'error',
        )
      }
      return payload as SetupInfo
    }),

  setupMfaForSession: () =>
    request<SetupInfo>('/auth/mfa/setup', { method: 'POST', body: {} }),

  activateMfa: (mfa_token: string, code: string) =>
    request<ActivateResult>('/auth/mfa/activate', {
      method: 'POST',
      body: { mfa_token, code },
      auth: false,
    }),

  disableMfa: (password: string, code: string) =>
    request<null>('/auth/mfa/disable', { method: 'POST', body: { password, code } }),

  rotateRecoveryCodes: (password: string, code: string) =>
    request<{ recovery_codes: string[] }>('/auth/mfa/recovery-codes', {
      method: 'POST',
      body: { password, code },
    }),

  verifyEmail: (token: string) =>
    request<{ verified: boolean; email: string }>('/auth/email/verify', {
      method: 'POST',
      body: { token },
      auth: false,
    }),

  resendEmailVerification: () =>
    request<{ email_verified: boolean; message: string }>('/auth/email/resend', {
      method: 'POST',
      body: {},
    }),

  nurseDocuments: () => request<NurseDocumentMeta[]>('/nurses/documents'),
  uploadNurseDocument: async (file: File, credentialId?: string) => {
    const form = new FormData()
    form.append('file', file)
    if (credentialId) form.append('credential_id', credentialId)
    const headers: Record<string, string> = { 'X-Requested-With': 'XMLHttpRequest' }
    if (accessToken) headers.Authorization = `Bearer ${accessToken}`
    const response = await fetch(`${API_BASE}/nurses/documents`, {
      method: 'POST',
      headers,
      credentials: 'include',
      body: form,
    })
    if (!response.ok) throw await errorFrom(response)
    return (await response.json()) as NurseDocumentMeta
  },
  downloadNurseDocument: (id: string) => downloadFile(`/nurses/documents/${id}/download`),
  downloadAdminDocument: (id: string) =>
    downloadFile(`/operations/documents/${id}/download`),
  deleteNurseDocument: (id: string) =>
    request<null>(`/nurses/documents/${id}`, { method: 'DELETE' }),

  logout: () => request<null>('/auth/logout', { method: 'POST', auth: false }),
  logoutAll: () => request<null>('/auth/logout-all', { method: 'POST' }),

  me: () => request<User>('/auth/me'),
  updateProfile: (body: { full_name?: string; phone?: string }) =>
    request<User>('/auth/me', { method: 'PATCH', body }),

  changePassword: (current_password: string, new_password: string) =>
    request<null>('/auth/password/change', {
      method: 'POST',
      body: { current_password, new_password },
    }),

  requestPasswordReset: (email: string) =>
    request<{ message: string }>('/auth/password/reset/request', {
      method: 'POST',
      body: { email },
      auth: false,
    }),

  confirmPasswordReset: (token: string, new_password: string) =>
    request<null>('/auth/password/reset/confirm', {
      method: 'POST',
      body: { token, new_password },
      auth: false,
    }),

  sessions: () => request<Session[]>('/auth/sessions'),
  revokeSession: (id: string) => request<null>(`/auth/sessions/${id}/revoke`, { method: 'POST' }),

  services: () => request<Service[]>('/catalogue/services', { auth: false }),
  service: (slug: string) =>
    request<Service>(`/catalogue/services/${slug}`, { auth: false }),
  serviceAreas: () => request<ServiceArea[]>('/catalogue/service-areas', { auth: false }),

  patientProfile: () => request<PatientProfile>('/patients/profile'),
  updatePatientProfile: (body: Partial<PatientProfile>) =>
    request<PatientProfile>('/patients/profile', { method: 'PATCH', body }),
  recipients: () => request<CareRecipient[]>('/patients/recipients'),
  createRecipient: (body: {
    full_name: string
    relationship: string
    date_of_birth?: string
    phone?: string
    authorisation_note: string
    consent_to_care: boolean
  }) => request<CareRecipient>('/patients/recipients', { method: 'POST', body }),
  deleteRecipient: (id: string) =>
    request<null>(`/patients/recipients/${id}`, { method: 'DELETE' }),

  availability: (from?: string, to?: string) => {
    const params = new URLSearchParams()
    if (from) params.set('date_from', from)
    if (to) params.set('date_to', to)
    return request<Availability>(`/bookings/availability?${params.toString()}`)
  },
  appointments: () => request<Appointment[]>('/bookings/'),
  createAppointment: (body: BookingInput) =>
    request<Appointment>('/bookings/', { method: 'POST', body }),
  cancelAppointment: (reference: string, reason: string) =>
    request<Appointment>(`/bookings/${reference}/cancel`, { method: 'POST', body: { reason } }),

  nurseProfile: () => request<NurseProfile>('/nurses/profile'),
  updateNurseProfile: (body: Partial<NurseProfile>) =>
    request<NurseProfile>('/nurses/profile', { method: 'PATCH', body }),
  nurseCredentials: () => request<NurseCredential[]>('/nurses/credentials'),
  createNurseCredential: (body: {
    kind: string
    title: string
    reference_number: string
    issuer?: string
    issued_on?: string
    expires_on?: string
  }) => request<NurseCredential>('/nurses/credentials', { method: 'POST', body }),
  deleteNurseCredential: (id: string) =>
    request<null>(`/nurses/credentials/${id}`, { method: 'DELETE' }),
  nurseAvailability: () => request<AvailabilitySlot[]>('/nurses/availability'),
  updateNurseAvailability: (slots: Omit<AvailabilitySlot, 'id'>[]) =>
    request<AvailabilitySlot[]>('/nurses/availability', { method: 'PUT', body: { slots } }),
  nurseTimeOff: () => request<NurseTimeOff[]>('/nurses/time-off'),
  addNurseTimeOff: (body: { start_date: string; end_date: string; reason?: string }) =>
    request<NurseTimeOff>('/nurses/time-off', { method: 'POST', body }),
  deleteNurseTimeOff: (id: string) =>
    request<null>(`/nurses/time-off/${id}`, { method: 'DELETE' }),
  nurseSchedule: (from?: string, to?: string) => {
    const params = new URLSearchParams()
    if (from) params.set('date_from', from)
    if (to) params.set('date_to', to)
    return request<NurseSchedule>(`/nurses/schedule?${params.toString()}`)
  },
  nurseVisits: () => request<NurseVisitSummary[]>('/nurse/visits'),
  nurseVisit: (reference: string) => request<VisitDetail>(`/nurse/visits/${reference}`),
  updateNurseVisitNotes: (
    reference: string,
    body: { summary?: string; patient_present?: boolean | null },
  ) => request<VisitDetail>(`/nurse/visits/${reference}/notes`, { method: 'PATCH', body }),
  updateNurseVisitStatus: (
    reference: string,
    body: {
      status: string
      summary?: string
      patient_present?: boolean | null
      missed_reason?: string
    },
  ) => request<VisitDetail>(`/nurse/visits/${reference}/status`, { method: 'POST', body }),
  addNurseObservations: (
    reference: string,
    observations: { kind: string; value?: string; notes?: string }[],
  ) =>
    request<Observation[]>(`/nurse/visits/${reference}/observations`, {
      method: 'POST',
      body: { observations },
    }),
  addNurseConsent: (
    reference: string,
    body: {
      kind: string
      granted: boolean
      method: string
      granted_by_name: string
      relationship?: string
      note?: string
    },
  ) => request<VisitConsent>(`/nurse/visits/${reference}/consent`, { method: 'POST', body }),

  operationsAppointments: (params?: {
    status?: string
    unassigned?: boolean
    search?: string
    page?: number
    page_size?: number
  }) => {
    const query = new URLSearchParams()
    if (params?.status) query.set('status', params.status)
    if (params?.unassigned) query.set('unassigned', 'true')
    if (params?.search) query.set('search', params.search)
    if (params?.page) query.set('page', String(params.page))
    if (params?.page_size) query.set('page_size', String(params.page_size))
    return request<Paged<OperationsAppointment>>(`/operations/appointments?${query.toString()}`)
  },
  operationsNurses: (assignable = false) =>
    request<OperationsNurse[]>(`/operations/nurses${assignable ? '?assignable=true' : ''}`),
  assignAppointment: (reference: string, nurseId: string) =>
    request<OperationsAppointment>(`/operations/appointments/${reference}/assign`, {
      method: 'POST',
      body: { nurse_id: nurseId },
    }),
  cancelAppointmentAsBusiness: (reference: string, reason: string) =>
    request<OperationsAppointment>(`/operations/appointments/${reference}/cancel`, {
      method: 'POST',
      body: { reason },
    }),
  rescheduleAppointment: (reference: string, scheduled_date: string, time_window: string) =>
    request<OperationsAppointment>(`/operations/appointments/${reference}/reschedule`, {
      method: 'POST',
      body: { scheduled_date, time_window },
    }),
  adminCustomers: (params?: { search?: string; state?: string; page?: number; page_size?: number }) => {
    const query = new URLSearchParams()
    if (params?.search) query.set('search', params.search)
    if (params?.state) query.set('state', params.state)
    if (params?.page) query.set('page', String(params.page))
    if (params?.page_size) query.set('page_size', String(params.page_size))
    return request<Paged<AdminCustomer>>(`/operations/customers?${query.toString()}`)
  },
  adminCustomer: (id: string) =>
    request<AdminCustomer & { appointments: OperationsAppointment[]; payments: AdminPayment[] }>(
      `/operations/customers/${id}`,
    ),
  suspendAccount: (id: string, kind: 'customers' | 'nurses', reason: string) =>
    request<{ id: string; is_active: boolean }>(`/operations/${kind}/${id}/suspend`, {
      method: 'POST',
      body: { reason },
    }),
  restoreAccount: (id: string, kind: 'customers' | 'nurses') =>
    request<{ id: string; is_active: boolean }>(`/operations/${kind}/${id}/restore`, {
      method: 'DELETE',
    }),
  adminCredentials: (status = 'pending', page = 1, pageSize = 20) =>
    request<Paged<AdminCredential>>(
      `/operations/credentials?status=${status}&page=${page}&page_size=${pageSize}`,
    ),
  reviewCredential: (id: string, decision: 'verify' | 'reject', note: string) =>
    request<AdminCredential>(`/operations/credentials/${id}/review?decision=${decision}`, {
      method: 'POST',
      body: { note },
    }),
  adminNurse: (profileId: string) =>
    request<AdminNurseDetail>(`/operations/nurses/${profileId}`),
  verifyNurseProfile: (profileId: string, note: string) =>
    request<AdminNurseDetail>(`/operations/nurses/${profileId}/verification`, {
      method: 'POST',
      body: { note },
    }),
  revokeNurseVerification: (profileId: string) =>
    request<AdminNurseDetail>(`/operations/nurses/${profileId}/verification`, {
      method: 'DELETE',
    }),
  adminServices: () => request<AdminService[]>('/operations/services'),
  createService: (body: Partial<AdminService>) =>
    request<AdminService>('/operations/services', { method: 'POST', body }),
  updateService: (id: string, body: Partial<AdminService>) =>
    request<AdminService>(`/operations/services/${id}`, { method: 'PATCH', body }),
  adminAreas: () => request<AdminArea[]>('/operations/areas'),
  createArea: (body: Partial<AdminArea>) =>
    request<AdminArea>('/operations/areas', { method: 'POST', body }),
  updateArea: (id: string, body: Partial<AdminArea>) =>
    request<AdminArea>(`/operations/areas/${id}`, { method: 'PATCH', body }),
  adminComplaints: (status?: string, page = 1, pageSize = 25) => {
    const query = new URLSearchParams({ page: String(page), page_size: String(pageSize) })
    if (status) query.set('status', status)
    return request<Paged<AdminComplaint>>(`/operations/complaints?${query.toString()}`)
  },
  createComplaint: (body: {
    raised_by_name: string
    raised_by_email?: string
    raised_by_phone?: string
    category: string
    subject: string
    details: string
    appointment_reference?: string
  }) => request<AdminComplaint>('/operations/complaints', { method: 'POST', body }),
  updateComplaint: (id: string, status: string, note: string) =>
    request<AdminComplaint>(`/operations/complaints/${id}/status`, {
      method: 'POST',
      body: { status, note },
    }),
  adminPayments: (params?: { page?: number; page_size?: number; status?: string; method?: string }) => {
    const query = new URLSearchParams({
      page: String(params?.page || 1),
      page_size: String(params?.page_size || 25),
    })
    if (params?.status) query.set('status', params.status)
    if (params?.method) query.set('method', params.method)
    return request<Paged<AdminPayment>>(`/operations/payments?${query.toString()}`)
  },
  recordPayment: (body: {
    appointment_reference: string
    amount_kes: string
    method: string
    receipt_number?: string
  }) => request<AdminPayment>('/operations/payments', { method: 'POST', body }),
  refundPayment: (id: string, amount_kes: string, reason: string) =>
    request<AdminPayment>(`/operations/payments/${id}/refund`, {
      method: 'POST',
      body: { amount_kes, reason },
    }),
  adminReport: () => request<AdminReport>('/operations/reports/summary'),

  notifications: () =>
    request<NotificationFeed>('/notifications/'),
  notificationUnread: () => request<{ unread: number }>('/notifications/unread-count'),
  markNotificationRead: (id: string) =>
    request<NotificationItem>(`/notifications/${id}/read`, { method: 'POST' }),
  markAllNotificationsRead: () =>
    request<{ unread: number; marked: number }>('/notifications/read-all', { method: 'POST' }),
  notificationPreferences: () =>
    request<NotificationPreferences>('/notifications/preferences'),
  updateNotificationPreferences: (body: Partial<NotificationPreferences>) =>
    request<NotificationPreferences>('/notifications/preferences', { method: 'PUT', body }),

  messageDeliveries: (params?: {
    page?: number
    page_size?: number
    channel?: string
    status?: string
    kind?: string
    search?: string
  }) => {
    const query = new URLSearchParams({
      page: String(params?.page || 1),
      page_size: String(params?.page_size || 25),
    })
    if (params?.channel) query.set('channel', params.channel)
    if (params?.status) query.set('status', params.status)
    if (params?.kind) query.set('kind', params.kind)
    if (params?.search) query.set('search', params.search)
    return request<Paged<OutboundMessage>>(`/messaging/deliveries?${query.toString()}`)
  },
  retryDelivery: (id: string) =>
    request<OutboundMessage>(`/messaging/deliveries/${id}/retry`, { method: 'POST' }),
  runVisitReminders: () =>
    request<{ queued: number; skipped: number }>('/messaging/reminders/run', {
      method: 'POST',
    }),
  messageTemplates: () => request<MessageTemplate[]>('/messaging/templates'),

  initializePayment: (appointmentReference: string) =>
    request<GatewayTransaction>('/payments/initialize', {
      method: 'POST',
      body: { appointment_reference: appointmentReference },
    }),
  myPayments: () => request<GatewayTransaction[]>('/payments/'),
  myDataRequests: () => request<DataRequest[]>('/privacy/requests'),
  createDataRequest: (request_type: 'export' | 'correction' | 'erasure', details: string) =>
    request<DataRequest>('/privacy/requests', {
      method: 'POST',
      body: { request_type, details },
    }),
  exportMyData: () => downloadFile('/privacy/export'),
  verifyPayment: (reference: string) =>
    request<GatewayTransaction>(`/payments/${reference}/verify`, { method: 'POST' }),
  adminTransactions: (params?: {
    page?: number
    page_size?: number
    status?: string
    search?: string
  }) => {
    const query = new URLSearchParams({
      page: String(params?.page || 1),
      page_size: String(params?.page_size || 25),
    })
    if (params?.status) query.set('status', params.status)
    if (params?.search) query.set('search', params.search)
    return request<Paged<GatewayTransaction>>(
      `/operations/payments/transactions?${query.toString()}`,
    )
  },
  reconcileTransaction: (id: string) =>
    request<GatewayTransaction>(`/operations/payments/transactions/${id}/reconcile`, {
      method: 'POST',
    }),
  reconcileAllTransactions: () =>
    request<{ checked: number; changed: number; errors: number }>(
      '/operations/payments/transactions/reconcile',
      { method: 'POST' },
    ),
  refundTransaction: (id: string, amount_kes: string, reason: string) =>
    request<{ transaction: GatewayTransaction; refund: AdminRefund }>(
      `/operations/payments/transactions/${id}/refund`,
      { method: 'POST', body: { amount_kes, reason } },
    ),
}
