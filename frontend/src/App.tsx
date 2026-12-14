import type { ReactNode } from 'react'
import { lazy, Suspense } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import AppShell, { AppLoading } from './components/AppShell'
import InstallPrompt from './components/InstallPrompt'
import { useAuth } from './context/AuthContext'

const Landing = lazy(() => import('./pages/Landing'))
const Login = lazy(() => import('./pages/Login'))
const Register = lazy(() => import('./pages/Register'))
const Mfa = lazy(() => import('./pages/Mfa'))
const ForgotPassword = lazy(() => import('./pages/ForgotPassword'))
const ResetPassword = lazy(() => import('./pages/ResetPassword'))
const VerifyEmail = lazy(() => import('./pages/VerifyEmail'))
const NotFound = lazy(() => import('./pages/NotFound'))
const Overview = lazy(() => import('./pages/app/Overview'))
const Security = lazy(() => import('./pages/app/Security'))
const Privacy = lazy(() => import('./pages/app/Privacy'))
const Profile = lazy(() => import('./pages/app/Profile'))
const Book = lazy(() => import('./pages/app/Book'))
const Appointments = lazy(() => import('./pages/app/Appointments'))
const Payments = lazy(() => import('./pages/app/Payments'))
const Notifications = lazy(() => import('./pages/app/Notifications'))
const CareCircle = lazy(() => import('./pages/app/CareCircle'))
const Services = lazy(() => import('./pages/Services'))
const NurseToday = lazy(() => import('./pages/nurse/Today'))
const NurseVisits = lazy(() => import('./pages/nurse/Visits'))
const NurseVisitDetail = lazy(() => import('./pages/nurse/VisitDetail'))
const NurseAvailability = lazy(() => import('./pages/nurse/Availability'))
const NurseProfessionalProfile = lazy(() => import('./pages/nurse/ProfessionalProfile'))
const Assignments = lazy(() => import('./pages/admin/Assignments'))
const AdminBookings = lazy(() => import('./pages/admin/Bookings'))
const AdminNurses = lazy(() => import('./pages/admin/Nurses'))
const AdminCustomers = lazy(() => import('./pages/admin/Customers'))
const AdminServices = lazy(() => import('./pages/admin/Services'))
const AdminPayments = lazy(() => import('./pages/admin/Payments'))
const AdminComplaints = lazy(() => import('./pages/admin/Complaints'))
const AdminReports = lazy(() => import('./pages/admin/Reports'))
const AdminMessages = lazy(() => import('./pages/admin/Messages'))

function PortalHome() {
  const { user } = useAuth()
  if (user?.role === 'nurse') return <Navigate to="/app/nurse" replace />
  return <Overview />
}

function ProtectedRoute({ children }: { children: ReactNode }) {
  const { status } = useAuth()
  const location = useLocation()
  if (status === 'loading') return <AppLoading />
  if (status === 'anonymous') {
    return (
      <Navigate to="/login" replace state={{ from: `${location.pathname}${location.search}` }} />
    )
  }
  return <>{children}</>
}

function PublicOnly({ children }: { children: ReactNode }) {
  const { status } = useAuth()
  if (status === 'loading') return <AppLoading />
  if (status === 'authenticated') return <Navigate to="/app" replace />
  return <>{children}</>
}

function RouteFallback() {
  return <AppLoading />
}

export default function App() {
  return (
    <>
      <Suspense fallback={<RouteFallback />}>
        <Routes>
        <Route path="/" element={<Landing />} />
        <Route path="/services" element={<Services />} />
        <Route
          path="/login"
          element={
            <PublicOnly>
              <Login />
            </PublicOnly>
          }
        />
        <Route
          path="/register"
          element={
            <PublicOnly>
              <Register />
            </PublicOnly>
          }
        />
        <Route path="/mfa" element={<Mfa />} />
        <Route
          path="/forgot-password"
          element={
            <PublicOnly>
              <ForgotPassword />
            </PublicOnly>
          }
        />
        <Route path="/reset-password" element={<ResetPassword />} />
        <Route path="/verify-email" element={<VerifyEmail />} />
        <Route
          path="/app"
          element={
            <ProtectedRoute>
              <AppShell />
            </ProtectedRoute>
          }
        >
          <Route index element={<PortalHome />} />
          <Route path="nurse" element={<NurseToday />} />
          <Route path="nurse/visits" element={<NurseVisits />} />
          <Route path="nurse/visits/:reference" element={<NurseVisitDetail />} />
          <Route path="nurse/availability" element={<NurseAvailability />} />
          <Route path="nurse/profile" element={<NurseProfessionalProfile />} />
          <Route path="admin/assignments" element={<Assignments />} />
          <Route path="admin/bookings" element={<AdminBookings />} />
          <Route path="admin/nurses" element={<AdminNurses />} />
          <Route path="admin/customers" element={<AdminCustomers />} />
          <Route path="admin/services" element={<AdminServices />} />
          <Route path="admin/payments" element={<AdminPayments />} />
          <Route path="admin/complaints" element={<AdminComplaints />} />
          <Route path="admin/reports" element={<AdminReports />} />
          <Route path="admin/messages" element={<AdminMessages />} />
          <Route path="book" element={<Book />} />
          <Route path="appointments" element={<Appointments />} />
          <Route path="payments" element={<Payments />} />
          <Route path="notifications" element={<Notifications />} />
          <Route path="care-circle" element={<CareCircle />} />
          <Route path="security" element={<Security />} />
          <Route path="privacy" element={<Privacy />} />
          <Route path="profile" element={<Profile />} />
        </Route>
        <Route path="*" element={<NotFound />} />
      </Routes>
      </Suspense>
      <InstallPrompt />
    </>
  )
}