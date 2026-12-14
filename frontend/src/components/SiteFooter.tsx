import { Link } from 'react-router-dom'
import { Logo } from './ui'

export default function SiteFooter() {
  return (
    <footer className="border-t border-forest-950/10 bg-bone">
      <div className="container-mn py-14">
        <div className="grid gap-10 md:grid-cols-[1.4fr_1fr_1fr]">
          <div>
            <Logo />
            <p className="mt-5 max-w-xs text-sm leading-relaxed text-muted">
              Reliable, caring and professional nursing care in the place you heal best.
              Serving Nairobi homes with clinical diligence and quiet respect.
            </p>
            <p className="mt-5 text-[0.76rem] uppercase tracking-[0.18em] text-forest-700">
              Nairobi, Kenya
            </p>
          </div>
          <div>
            <p className="text-[0.7rem] font-semibold uppercase tracking-[0.18em] text-forest-700">
              Platform
            </p>
            <ul className="mt-4 space-y-2.5 text-sm text-muted">
              <li><Link className="transition hover:text-forest-950" to="/register">Create an account</Link></li>
              <li><Link className="transition hover:text-forest-950" to="/login">Patient sign in</Link></li>
              <li><Link className="transition hover:text-forest-950" to="/login">Nurse workspace</Link></li>
            </ul>
          </div>
          <div>
            <p className="text-[0.7rem] font-semibold uppercase tracking-[0.18em] text-forest-700">
              In an emergency
            </p>
            <p className="mt-4 text-sm leading-relaxed text-muted">
              Do not use this platform for emergencies. Call Kenya emergency services on
              <span className="font-semibold text-forest-950"> 999</span> or
              <span className="font-semibold text-forest-950"> 112</span>, or go to your nearest
              emergency department.
            </p>
          </div>
        </div>
        <div className="mt-12 flex flex-col gap-3 border-t border-forest-950/10 pt-6 text-[0.78rem] text-muted sm:flex-row sm:items-center sm:justify-between">
          <p>© {new Date().getFullYear()} Nurture Homecare Services. All rights reserved.</p>
          <p>Reliable · Caring · Professional</p>
        </div>
      </div>
    </footer>
  )
}
