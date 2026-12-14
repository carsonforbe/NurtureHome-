import type { ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { Check, Shield } from './icons'
import { Logo } from './ui'

export default function AuthLayout({
  children,
  eyebrow,
  title,
  description,
}: {
  children: ReactNode
  eyebrow: string
  title: string
  description?: string
}) {
  return (
    <div className="min-h-screen bg-bone lg:grid lg:grid-cols-[0.92fr_1.08fr]">
      <aside className="relative hidden overflow-hidden bg-forest-950 px-12 py-10 text-bone lg:flex lg:flex-col lg:justify-between">
        <div
          className="pointer-events-none absolute inset-0 opacity-80"
          style={{
            backgroundImage:
              'radial-gradient(circle at 18% 18%, rgba(71,141,115,0.35), transparent 42%), radial-gradient(circle at 88% 82%, rgba(199,161,90,0.16), transparent 38%)',
          }}
        />
        <div className="relative">
          <Logo light />
        </div>
        <div className="relative max-w-md">
          <p className="text-[0.7rem] font-semibold uppercase tracking-[0.24em] text-sage-300">
            Care, closer to home
          </p>
          <p className="mt-5 font-display text-[2.6rem] leading-[1.08] text-bone">
            Reliable, caring and professional care, brought to your door.
          </p>
          <ul className="mt-9 space-y-4 text-sm text-bone/70">
            {[
              'Qualified nurses, verified before they visit',
              'Private records protected at every step',
              'Clear consent before any care begins',
              'Nairobi-based, nurse-led service',
            ].map((item) => (
              <li key={item} className="flex items-start gap-3">
                <span className="mt-0.5 grid h-5 w-5 shrink-0 place-items-center rounded-full bg-bone/10">
                  <Check className="h-3.5 w-3.5 text-sage-300" />
                </span>
                {item}
              </li>
            ))}
          </ul>
        </div>
        <div className="relative flex items-center gap-3 text-[0.76rem] text-bone/50">
          <Shield className="h-4 w-4" />
          <span>Built for Kenya's health data protection requirements.</span>
        </div>
      </aside>

      <main className="flex min-h-screen flex-col">
        <div className="flex items-center justify-between px-5 py-6 sm:px-10 lg:hidden">
          <Logo />
          <Link to="/" className="text-sm font-medium text-forest-700 hover:text-forest-950">
            Back home
          </Link>
        </div>
        <div className="flex flex-1 items-center justify-center px-5 py-8 sm:px-10">
          <div className="w-full max-w-[27rem] animate-fade-up">
            <p className="eyebrow">{eyebrow}</p>
            <h1 className="mt-3 font-display text-[2.15rem] leading-[1.1] tracking-[-0.02em] text-forest-950 sm:text-[2.4rem]">
              {title}
            </h1>
            {description && (
              <p className="mt-3 text-[0.95rem] leading-relaxed text-muted">{description}</p>
            )}
            <div className="mt-8">{children}</div>
          </div>
        </div>
        <div className="hidden justify-center px-6 pb-8 text-center text-[0.72rem] text-muted lg:flex">
          For emergencies call 999 or 112. Do not use this platform for urgent care.
        </div>
      </main>
    </div>
  )
}
