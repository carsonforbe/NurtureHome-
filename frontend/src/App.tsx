import type { ReactNode } from 'react'
import { Navigate, Route, Routes, useLocation } from 'react-router-dom'
import AppShell, { AppLoading } from './components/AppShell'
import { useAuth } from './context/AuthContext'
import Landing from './pages/Landing'
import Login from './pages/Login'
import Register from './pages/Register'
import Mfa from './pages/Mfa'
import ForgotPassword from './pages/ForgotPassword'
import ResetPassword from './pages/ResetPassword'
import VerifyEmail from './pages/VerifyEmail'
import NotFound from './pages/NotFound'
import Overview from './pages/app/Overview'
import Security from './pages/app/Security'
import Privacy from './pages/app/Privacy'
import Profile from './pages/app/Profile'
import Book from './pages/app/Book'
import Appointments from './pages/app/Appointments'
import Payments from './pages/app/Payments'
import Notifications from './pages/app/Notifications'
import CareCircle from './pages/app/CareCircle'
import Services from './pages/Services'
import NurseToday from './pages/nurse/Today'
import NurseVisits from './pages/nurse/Visits'
import NurseVisitDetail from './pages/nurse/VisitDetail'
import NurseAvailability from './pages/nurse/Availability'
import NurseProfessionalProfile from './pages/nurse/ProfessionalProfile'
import Assignments from './pages/admin/Assignments'
import AdminBookings from './pages/admin/Bookings'
import AdminNurses from './pages/admin/Nurses'
import AdminCustomers from './pages/admin/Customers'
import AdminServices from './pages/admin/Services'
import AdminPayments from './pages/admin/Payments'
import AdminComplaints from './pages/admin/Complaints'
import AdminReports from './pages/admin/Reports'
import AdminMessages from './pages/admin/Messages'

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

export default function App() {
  return (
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
  )
}
