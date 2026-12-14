import type { ReactNode, SVGProps } from 'react'

type IconProps = SVGProps<SVGSVGElement>

function Base({ children, ...props }: IconProps & { children: ReactNode }) {
  return (
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={1.6}
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      {...props}
    >
      {children}
    </svg>
  )
}

export const ArrowRight = (p: IconProps) => (
  <Base {...p}><path d="M4 12h16M14 6l6 6-6 6" /></Base>
)
export const ArrowLeft = (p: IconProps) => (
  <Base {...p}><path d="M20 12H4M10 6l-6 6 6 6" /></Base>
)
export const Check = (p: IconProps) => (
  <Base {...p}><path d="M4.5 12.5l5 5 10-11" /></Base>
)
export const Shield = (p: IconProps) => (
  <Base {...p}><path d="M12 3l7 3v5.5c0 4.4-3 8.1-7 9.5-4-1.4-7-5.1-7-9.5V6l7-3z" /><path d="M9 12l2 2 4-4.5" /></Base>
)
export const Lock = (p: IconProps) => (
  <Base {...p}><rect x="4.5" y="10" width="15" height="10.5" rx="2.5" /><path d="M8 10V7.5a4 4 0 0 1 8 0V10" /><path d="M12 14.5v2" /></Base>
)
export const Clock = (p: IconProps) => (
  <Base {...p}><circle cx="12" cy="12" r="8.5" /><path d="M12 7.5V12l3 2" /></Base>
)
export const Home = (p: IconProps) => (
  <Base {...p}><path d="M4 10.5L12 4l8 6.5V20h-5.5v-5h-5v5H4z" /></Base>
)
export const HeartPulse = (p: IconProps) => (
  <Base {...p}><path d="M20.5 8.9c0 5.2-8.5 10-8.5 10s-8.5-4.8-8.5-10a4.6 4.6 0 0 1 8.2-2.9L12 6.6l.3-.6A4.6 4.6 0 0 1 20.5 8.9z" /><path d="M7.5 11h2l1.2-2.2 1.9 4.4 1.2-2.2h2.7" /></Base>
)
export const Stethoscope = (p: IconProps) => (
  <Base {...p}><path d="M5 4v5a4 4 0 0 0 8 0V4" /><path d="M9 13v2.5a4.5 4.5 0 0 0 9 0V13" /><circle cx="18" cy="11" r="2" /></Base>
)
export const Phone = (p: IconProps) => (
  <Base {...p}><path d="M6.5 4.5h3l1.5 4-2 1.4a12 12 0 0 0 5.1 5.1l1.4-2 4 1.5v3a2 2 0 0 1-2.2 2A15.5 15.5 0 0 1 4.5 6.7a2 2 0 0 1 2-2.2z" /></Base>
)
export const MapPin = (p: IconProps) => (
  <Base {...p}><path d="M12 21s7-5.7 7-11a7 7 0 1 0-14 0c0 5.3 7 11 7 11z" /><circle cx="12" cy="10" r="2.6" /></Base>
)
export const Calendar = (p: IconProps) => (
  <Base {...p}><rect x="4" y="5.5" width="16" height="15" rx="3" /><path d="M8 3.5v4M16 3.5v4M4 10h16" /><path d="M8.5 14h2M13.5 14h2M8.5 17h2" /></Base>
)
export const Mail = (p: IconProps) => (
  <Base {...p}><rect x="3.5" y="5.5" width="17" height="13" rx="2.5" /><path d="M4 7l8 6 8-6" /></Base>
)
export const Menu = (p: IconProps) => (
  <Base {...p}><path d="M4 7h16M4 12h16M4 17h16" /></Base>
)
export const Close = (p: IconProps) => (
  <Base {...p}><path d="M6 6l12 12M18 6L6 18" /></Base>
)
export const Eye = (p: IconProps) => (
  <Base {...p}><path d="M2.5 12S6 5.5 12 5.5 21.5 12 21.5 12 18 18.5 12 18.5 2.5 12 2.5 12z" /><circle cx="12" cy="12" r="3" /></Base>
)
export const EyeOff = (p: IconProps) => (
  <Base {...p}><path d="M4 4l16 16" /><path d="M9.9 5.9A9.7 9.7 0 0 1 12 5.5c6 0 9.5 6.5 9.5 6.5a17 17 0 0 1-3 3.7M6.4 7.6A17 17 0 0 0 2.5 12S6 18.5 12 18.5c1 0 2-.2 2.9-.6" /></Base>
)
export const Copy = (p: IconProps) => (
  <Base {...p}><rect x="9" y="9" width="11" height="11" rx="2.5" /><path d="M15 9V6.5A2.5 2.5 0 0 0 12.5 4H6.5A2.5 2.5 0 0 0 4 6.5v6A2.5 2.5 0 0 0 6.5 15H9" /></Base>
)
export const Download = (p: IconProps) => (
  <Base {...p}><path d="M12 3v12M7.5 10.5L12 15l4.5-4.5" /><path d="M4 20h16" /></Base>
)
export const LogOut = (p: IconProps) => (
  <Base {...p}><path d="M14 4h3.5A2.5 2.5 0 0 1 20 6.5v11A2.5 2.5 0 0 1 17.5 20H14" /><path d="M9 8l-4 4 4 4M5 12h11" /></Base>
)
export const UserIcon = (p: IconProps) => (
  <Base {...p}><circle cx="12" cy="8" r="3.8" /><path d="M4.5 20a7.5 7.5 0 0 1 15 0" /></Base>
)
export const Key = (p: IconProps) => (
  <Base {...p}><circle cx="8" cy="15" r="4" /><path d="M11 12l8.5-8.5M17 6l2 2M15 8l2 2" /></Base>
)
export const AlertTriangle = (p: IconProps) => (
  <Base {...p}><path d="M12 4l9 16H3l9-16z" /><path d="M12 10v4" /><path d="M12 17.2v.2" /></Base>
)
export const Sparkle = (p: IconProps) => (
  <Base {...p}><path d="M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8L12 3z" /><path d="M19 16.5l.7 2 2 .7-2 .7-.7 2-.7-2-2-.7 2-.7.7-2z" /></Base>
)
export const ChevronRight = (p: IconProps) => (
  <Base {...p}><path d="M9 5l7 7-7 7" /></Base>
)
export const Bell = (p: IconProps) => (
  <Base {...p}><path d="M6 9a6 6 0 1 1 12 0c0 3.2 1 4.8 2 6H4c1-1.2 2-2.8 2-6z" /><path d="M10 18.5a2.2 2.2 0 0 0 4 0" /></Base>
)
export const CreditCard = (p: IconProps) => (
  <Base {...p}><rect x="3" y="5.5" width="18" height="13" rx="2.5" /><path d="M3 10h18M7 15h4" /></Base>
)
