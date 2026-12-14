import { useEffect, useState } from 'react'
import { Link, useLocation } from 'react-router-dom'
import { useAuth } from '../context/AuthContext'
import { Close, Menu } from './icons'
import { ButtonLink, Logo } from './ui'

const navLinks = [
  { label: 'Services', href: '/services' },
  { label: 'How it works', href: '/#how-it-works' },
  { label: 'Safety', href: '/#safety' },
]

export default function SiteHeader() {
  const [open, setOpen] = useState(false)
  const { user } = useAuth()
  const location = useLocation()

  useEffect(() => {
    setOpen(false)
  }, [location.pathname])

  return (
    <header className="sticky top-0 z-40 border-b border-forest-950/[0.06] bg-bone/85 backdrop-blur-xl">
      <div className="container-mn flex h-[4.75rem] items-center justify-between gap-6">
        <Logo />
        <nav className="hidden items-center gap-8 md:flex" aria-label="Primary">
{navLinks.map((link) => (
            <Link
              key={link.href}
              to={link.href}
              className="text-[0.86rem] font-medium text-forest-950/70 transition hover:text-forest-950"
            >
              {link.label}
            </Link>
          ))}
        </nav>
        <div className="hidden items-center gap-2.5 sm:flex">
          {user ? (
            <ButtonLink to="/app" size="sm">
              Open portal
            </ButtonLink>
          ) : (
            <>
              <Link
                to="/login"
                className="rounded-full px-4 py-2 text-[0.86rem] font-medium text-forest-950/80 transition hover:bg-forest-900/[0.05] hover:text-forest-950"
              >
                Sign in
              </Link>
              <ButtonLink to="/register" size="sm">
                Book care
              </ButtonLink>
            </>
          )}
        </div>
        <button
          type="button"
          onClick={() => setOpen((value) => !value)}
          className="grid h-10 w-10 place-items-center rounded-full text-forest-950 ring-1 ring-forest-900/10 md:hidden"
          aria-expanded={open}
          aria-controls="mobile-nav"
          aria-label={open ? 'Close menu' : 'Open menu'}
        >
          {open ? <Close className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </div>

      {open && (
        <div id="mobile-nav" className="border-t border-forest-950/[0.06] bg-bone px-5 pb-6 pt-4 md:hidden">
          <nav className="flex flex-col gap-1" aria-label="Mobile">
            {navLinks.map((link) => (
              <Link
                key={link.href}
                to={link.href}
                onClick={() => setOpen(false)}
                className="rounded-xl px-3 py-3 text-sm font-medium text-forest-950/80 hover:bg-forest-900/[0.04]"
              >
                {link.label}
              </Link>
            ))}
          </nav>
          <div className="mt-4 grid grid-cols-2 gap-3">
            {user ? (
              <ButtonLink to="/app" className="col-span-2" size="md">
                Open portal
              </ButtonLink>
            ) : (
              <>
                <ButtonLink to="/login" variant="secondary">
                  Sign in
                </ButtonLink>
                <ButtonLink to="/register">Book care</ButtonLink>
              </>
            )}
          </div>
        </div>
      )}
    </header>
  )
}
