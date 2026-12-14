import { NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import NotificationBell from './NotificationBell'
import {
  AlertTriangle,
  Bell,
  Calendar,
  CreditCard,
  HeartPulse,
  Home,
  Key,
  Lock,
  LogOut,
  Mail,
  Shield,
  Sparkle,
  Stethoscope,
  UserIcon,
} from './icons'
import { Badge, Logo, Spinner } from './ui'

const patientNavItems = [
  { to: '/app', label: 'Overview', icon: Home, end: true },
  { to: '/app/book', label: 'Book care', icon: Stethoscope },
  { to: '/app/appointments', label: 'Appointments', icon: Calendar },
  { to: '/app/payments', label: 'Payments', icon: CreditCard },
  { to: '/app/notifications', label: 'Notifications', icon: Bell },
  { to: '/app/care-circle', label: 'Care circle', icon: UserIcon },
  { to: '/app/privacy', label: 'Privacy', icon: Shield },
  { to: '/app/security', label: 'Security', icon: Lock },
  { to: '/app/profile', label: 'Profile', icon: UserIcon },
]

const nurseNavItems = [
  { to: '/app/nurse', label: 'Today', icon: Home, end: true },
  { to: '/app/nurse/visits', label: 'Visits', icon: Stethoscope },
  { to: '/app/nurse/availability', label: 'Availability', icon: Calendar },
  { to: '/app/nurse/profile', label: 'Professional profile', icon: UserIcon },
  { to: '/app/security', label: 'Security', icon: Lock },
  { to: '/app/profile', label: 'Account', icon: UserIcon },
]

const adminNavItems = [
  { to: '/app', label: 'Overview', icon: Home, end: true },
  { to: '/app/admin/reports', label: 'Reports', icon: HeartPulse },
  { to: '/app/admin/bookings', label: 'All bookings', icon: Calendar },
  { to: '/app/admin/assignments', label: 'Assign visits', icon: Stethoscope },
  { to: '/app/admin/nurses', label: 'Nurses', icon: Shield },
  { to: '/app/admin/customers', label: 'Customers', icon: UserIcon },
  { to: '/app/admin/payments', label: 'Payments', icon: Key },
  { to: '/app/admin/complaints', label: 'Complaints', icon: AlertTriangle },
  { to: '/app/admin/messages', label: 'Messages', icon: Mail },
  { to: '/app/admin/services', label: 'Services and prices', icon: Sparkle },
  { to: '/app/security', label: 'Security', icon: Lock },
  { to: '/app/profile', label: 'Profile', icon: UserIcon },
]

const roleLabel: Record<string, string> = {
  patient: 'Patient',
  nurse: 'Nurse',
  admin: 'Administrator',
}

export function initials(name: string) {
  return name
    .split(' ')
    .filter(Boolean)
    .slice(0, 2)
    .map((part) => part[0]?.toUpperCase())
    .join('')
}

export default function AppShell() {
  const { user, logout } = useAuth()
  const navItems =
    user?.role === 'patient'
      ? patientNavItems
      : user?.role === 'nurse'
        ? nurseNavItems
        : adminNavItems

  return (
    <div className="app-surface min-h-screen">
      {/* Desktop sidebar */}
      <aside className="fixed inset-y-0 left-0 z-30 hidden w-[17.5rem] flex-col bg-forest-950 px-5 py-6 text-bone lg:flex">
        <div className="flex items-center justify-between gap-2 px-1">
          <Logo light />
          <NotificationBell light />
        </div>
        <nav className="no-scrollbar mt-10 flex flex-1 flex-col gap-1.5 overflow-y-auto" aria-label="Portal">
          {navItems.map((item) => (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.end}
              className={({ isActive }) =>
                `flex items-center gap-3 rounded-2xl px-4 py-3 text-[0.88rem] font-medium transition ${
                  isActive
                    ? 'bg-bone/[0.10] text-bone'
                    : 'text-bone/55 hover:bg-bone/[0.05] hover:text-bone/85'
                }`
              }
            >
              <item.icon className="h-[1.1rem] w-[1.1rem]" />
              {item.label}
            </NavLink>
          ))}
        </nav>
        <div className="rounded-2xl border border-bone/10 bg-bone/[0.04] p-4">
          <div className="flex items-center gap-3">
            <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-sage-300/20 font-display text-sm text-sage-200">
              {user ? initials(user.full_name) : 'MN'}
            </span>
            <div className="min-w-0">
              <p className="truncate text-[0.84rem] font-medium text-bone">{user?.full_name}</p>
              <p className="truncate text-[0.72rem] text-bone/50">{user?.email}</p>
            </div>
          </div>
          <div className="mt-3 flex items-center justify-between">
            <span className="rounded-full bg-bone/10 px-2.5 py-1 text-[0.65rem] font-semibold uppercase tracking-[0.12em] text-sage-200">
              {user ? roleLabel[user.role] : ''}
            </span>
            <button
              type="button"
              onClick={() => void logout()}
              className="inline-flex items-center gap-1.5 rounded-full px-2 py-1 text-[0.72rem] text-bone/55 transition hover:text-bone"
            >
              <LogOut className="h-3.5 w-3.5" />
              Sign out
            </button>
          </div>
        </div>
      </aside>

      <div className="lg:pl-[17.5rem]">
        {/* Mobile header */}
        <header className="sticky top-0 z-20 border-b border-forest-950/[0.07] bg-bone/85 backdrop-blur-xl lg:hidden">
          <div className="flex h-[4.25rem] items-center justify-between px-5">
            <Logo compact />
            <div className="flex items-center gap-3">
              <NotificationBell />
              <Badge tone="sage">{user ? roleLabel[user.role] : ''}</Badge>
              <button
                type="button"
                onClick={() => void logout()}
                className="grid h-9 w-9 place-items-center rounded-full text-forest-800 ring-1 ring-forest-900/10"
                aria-label="Sign out"
              >
                <LogOut className="h-4 w-4" />
              </button>
            </div>
          </div>
          <nav className="no-scrollbar flex gap-1 overflow-x-auto px-4 pb-3" aria-label="Portal">
            {navItems.map((item) => (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.end}
                className={({ isActive }) =>
                  `whitespace-nowrap rounded-full px-4 py-2 text-[0.8rem] font-medium transition ${
                    isActive
                      ? 'bg-forest-900 text-bone'
                      : 'bg-white text-forest-950/65 ring-1 ring-inset ring-forest-900/10'
                  }`
                }
              >
                {item.label}
              </NavLink>
            ))}
          </nav>
        </header>

        <main className="mx-auto w-full max-w-6xl px-5 py-8 sm:px-8 lg:py-12">
          <Outlet />
        </main>
        <footer className="mx-auto flex max-w-6xl flex-col gap-1 px-5 pb-8 text-[0.72rem] text-muted sm:flex-row sm:items-center sm:justify-between sm:px-8">
          <span>Nurture Homecare Services · Private health platform</span>
          <span>For emergencies call 999 or 112.</span>
        </footer>
      </div>
    </div>
  )
}

export function AppLoading() {
  return (
    <div className="app-surface flex min-h-screen items-center justify-center">
      <div className="flex flex-col items-center gap-4">
        <Spinner className="h-8 w-8 text-forest-800" />
        <p className="text-sm text-muted">Securing your session…</p>
      </div>
    </div>
  )
}
