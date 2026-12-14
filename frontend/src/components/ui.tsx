import { useId, type ButtonHTMLAttributes, type InputHTMLAttributes, type ReactNode } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight } from './icons'

export function BrandEmblem({
  className = 'h-10 w-10',
  light = false,
}: {
  className?: string
  light?: boolean
}) {
  const ink = light ? '#0A2C34' : '#F8F5EE'
  return (
    <svg viewBox="0 0 48 48" className={className} aria-hidden="true">
      <circle cx="24" cy="24" r="23" fill={light ? '#F8F5EE' : '#0A2C34'} />
      <circle
        cx="24"
        cy="24"
        r="18.5"
        fill="none"
        stroke={light ? '#0A2C34' : '#F8F5EE'}
        strokeOpacity="0.45"
        strokeWidth="0.9"
      />
      <circle cx="24" cy="24" r="9" fill="#12A6B8" />
      <path
        d="M12.2 21.6l.8 2.1 2.1.8-2.1.8-.8 2.1-.8-2.1-2.1-.8 2.1-.8.8-2.1z"
        fill={ink}
      />
      <path
        d="M35.8 21.6l.8 2.1 2.1.8-2.1.8-.8 2.1-.8-2.1-2.1-.8 2.1-.8.8-2.1z"
        fill={ink}
      />
    </svg>
  )
}

export function Logo({
  light = false,
  to = '/',
  compact = false,
}: {
  light?: boolean
  to?: string
  compact?: boolean
}) {
  return (
    <Link to={to} className="group inline-flex items-center gap-3" aria-label="Nurture Homecare home">
      <BrandEmblem light={light} className="h-10 w-10 shrink-0" />
      <span className="leading-tight">
        <span
          className={`block font-display text-[1.18rem] leading-none tracking-[-0.01em] ${
            light ? 'text-bone' : 'text-forest-950'
          }`}
        >
          Nurture
        </span>
        <span
          className={`mt-0.5 block text-[0.58rem] font-semibold uppercase tracking-[0.3em] ${
            light ? 'text-bone/70' : 'text-forest-700'
          }`}
        >
          Homecare
        </span>
        {!compact && (
          <span
            className={`mt-1 block text-[0.6rem] tracking-[0.03em] ${
              light ? 'text-bone/45' : 'text-muted'
            }`}
          >
            Reliable · Caring · Professional
          </span>
        )}
      </span>
    </Link>
  )
}

type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger' | 'light'
type ButtonSize = 'sm' | 'md' | 'lg'

const buttonStyles: Record<ButtonVariant, string> = {
  primary:
    'bg-forest-900 text-bone hover:bg-forest-800 active:bg-forest-950 shadow-sm disabled:bg-forest-900/50',
  secondary:
    'bg-white text-forest-950 ring-1 ring-inset ring-forest-900/15 hover:bg-forest-50 active:bg-forest-100',
  ghost: 'bg-transparent text-forest-800 hover:bg-forest-900/[0.06]',
  danger:
    'bg-white text-red-700 ring-1 ring-inset ring-red-200 hover:bg-red-50',
  light: 'bg-bone text-forest-950 hover:bg-white',
}

const buttonSizes: Record<ButtonSize, string> = {
  sm: 'h-9 px-4 text-[0.82rem]',
  md: 'h-11 px-5 text-[0.9rem]',
  lg: 'h-[3.25rem] px-7 text-[0.95rem]',
}

export function Button({
  variant = 'primary',
  size = 'md',
  loading = false,
  className = '',
  children,
  disabled,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: ButtonVariant
  size?: ButtonSize
  loading?: boolean
}) {
  return (
    <button
      className={`inline-flex items-center justify-center gap-2 rounded-full font-medium transition disabled:cursor-not-allowed disabled:opacity-60 ${buttonStyles[variant]} ${buttonSizes[size]} ${className}`}
      disabled={disabled || loading}
      {...props}
    >
      {loading && <Spinner className="h-4 w-4" />}
      {children}
    </button>
  )
}

export function ButtonLink({
  to,
  children,
  variant = 'primary',
  size = 'md',
  className = '',
}: {
  to: string
  children: ReactNode
  variant?: ButtonVariant
  size?: ButtonSize
  className?: string
}) {
  return (
    <Link
      to={to}
      className={`inline-flex items-center justify-center gap-2 rounded-full font-medium transition ${buttonStyles[variant]} ${buttonSizes[size]} ${className}`}
    >
      {children}
    </Link>
  )
}

export function Spinner({ className = 'h-5 w-5' }: { className?: string }) {
  return (
    <svg className={`animate-spin ${className}`} viewBox="0 0 24 24" fill="none" aria-hidden="true">
      <circle cx="12" cy="12" r="9" stroke="currentColor" strokeOpacity="0.25" strokeWidth="3" />
      <path d="M21 12a9 9 0 0 0-9-9" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
    </svg>
  )
}

export function Input({
  label,
  error,
  hint,
  right,
  className = '',
  id: providedId,
  ...props
}: InputHTMLAttributes<HTMLInputElement> & {
  label: string
  error?: string
  hint?: string
  right?: ReactNode
}) {
  const generatedId = useId()
  const id = providedId || generatedId
  return (
    <div>
      <label htmlFor={id} className="field-label">
        {label}
      </label>
      <div className="relative">
        <input
          id={id}
          className={`field-input ${right ? 'pr-14' : ''} ${
            error ? 'border-red-400 focus:border-red-500 focus:ring-red-500/10' : ''
          } ${className}`}
          aria-invalid={!!error}
          aria-describedby={error ? `${id}-error` : hint ? `${id}-hint` : undefined}
          {...props}
        />
        {right && <div className="absolute inset-y-0 right-1 flex items-center pr-2">{right}</div>}
      </div>
      {error ? (
        <p id={`${id}-error`} className="mt-1.5 text-[0.8rem] text-red-700">
          {error}
        </p>
      ) : hint ? (
        <p id={`${id}-hint`} className="mt-1.5 text-[0.8rem] text-muted">
          {hint}
        </p>
      ) : null}
    </div>
  )
}

export function Alert({
  children,
  variant = 'error',
  className = '',
}: {
  children: ReactNode
  variant?: 'error' | 'success' | 'info' | 'warning'
  className?: string
}) {
  const styles = {
    error: 'border-red-200 bg-red-50/80 text-red-800',
    success: 'border-forest-200 bg-forest-50 text-forest-900',
    info: 'border-sage-300 bg-sage-100/70 text-forest-900',
    warning: 'border-amber-200 bg-amber-50 text-amber-900',
  }[variant]
  return (
    <div
      role={variant === 'error' ? 'alert' : 'status'}
      className={`rounded-2xl border px-4 py-3 text-sm leading-relaxed ${styles} ${className}`}
    >
      {children}
    </div>
  )
}

export function Badge({
  children,
  tone = 'sage',
  className = '',
}: {
  children: ReactNode
  tone?: 'sage' | 'gold' | 'emerald' | 'muted'
  className?: string
}) {
  const styles = {
    sage: 'bg-sage-100 text-forest-800 ring-sage-300/70',
    gold: 'bg-gold/10 text-[#7a5c22] ring-gold/30',
    emerald: 'bg-forest-900 text-bone ring-forest-900',
    muted: 'bg-black/5 text-muted ring-black/5',
  }[tone]
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-[0.7rem] font-semibold ring-1 ring-inset ${styles} ${className}`}
    >
      {children}
    </span>
  )
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string
  description: string
  action?: ReactNode
}) {
  return (
    <div className="rounded-2xl border border-dashed border-forest-900/15 bg-sage-50/50 px-6 py-10 text-center">
      <p className="font-display text-lg text-forest-950">{title}</p>
      <p className="mx-auto mt-2 max-w-md text-sm leading-relaxed text-muted">{description}</p>
      {action && <div className="mt-5 flex justify-center">{action}</div>}
    </div>
  )
}

export function PageLoader({ label = 'Loading your account' }: { label?: string }) {
  return (
    <div className="flex min-h-[60vh] flex-col items-center justify-center gap-4 text-forest-800">
      <Spinner className="h-8 w-8" />
      <p className="text-sm text-muted">{label}</p>
    </div>
  )
}

export function TextLink({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a className="link-quiet inline-flex items-center gap-1 text-sm" href={href}>
      {children}
      <ArrowRight className="h-3.5 w-3.5" />
    </a>
  )
}
