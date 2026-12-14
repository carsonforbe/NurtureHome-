import { Link } from 'react-router-dom'
import SiteHeader from '../components/SiteHeader'
import SiteFooter from '../components/SiteFooter'
import {
  AlertTriangle,
  ArrowRight,
  Calendar,
  Check,
  HeartPulse,
  Home,
  Lock,
  MapPin,
  Shield,
  Sparkle,
  Stethoscope,
} from '../components/icons'
import { Badge, ButtonLink } from '../components/ui'

const careServices = [
  {
    icon: HeartPulse,
    title: 'Post-surgery recovery',
    description:
      'Wound checks, dressing changes and recovery monitoring by a nurse who knows the plan.',
  },
  {
    icon: Home,
    title: 'Maternal and newborn care',
    description:
      'Gentle support for new mothers at home, from feeding guidance to newborn observation.',
  },
  {
    icon: Stethoscope,
    title: 'Elderly and palliative support',
    description:
      'Attentive, dignified nursing support for older adults and families who care for them.',
  },
  {
    icon: Shield,
    title: 'Wound and dressing care',
    description:
      'Sterile technique, clear records and consistent follow-up for surgical and chronic wounds.',
  },
  {
    icon: Calendar,
    title: 'Chronic condition monitoring',
    description:
      'Blood pressure, glucose and medication adherence observations, reported to your clinician.',
  },
  {
    icon: Sparkle,
    title: 'Health checks at home',
    description:
      'Routine observations and health reviews in your own space, with a written record you keep.',
  },
]

const commitments = [
  {
    title: 'Consent comes first',
    body: 'Every visit begins with a clear explanation and documented consent. You can pause or decline care at any time.',
  },
  {
    title: 'Qualified hands only',
    body: 'Care is delivered by registered nurses whose credentials are verified before they enter your home.',
  },
  {
    title: 'Records that protect you',
    body: 'Clinical notes are attributable, private and access-controlled. Corrections are traceable, never erased.',
  },
]

const trustItems: { icon: typeof Shield; label: string }[] = [
  { icon: Shield, label: 'Verified nurses' },
  { icon: Lock, label: 'Private health records' },
  { icon: Home, label: 'Care in your home' },
  { icon: Check, label: 'Documented consent' },
]

const steps = [
  {
    number: '01',
    title: 'Choose the care you need',
    body: 'Browse nurse-led services and compare clear, upfront pricing.',
  },
  {
    number: '02',
    title: 'Pick a time that fits',
    body: 'Choose an available home visit and share the patient details we need to prepare.',
  },
  {
    number: '03',
    title: 'Care comes to you',
    body: 'A verified nurse arrives, documents the visit and leaves you with a clear next step.',
  },
]

export default function Landing() {
  return (
    <div className="min-h-screen overflow-x-hidden bg-bone">
      <SiteHeader />
      <main>
        {/* Hero */}
        <section className="relative">
          <div
            className="pointer-events-none absolute inset-0 -z-0"
            style={{
              backgroundImage:
                'radial-gradient(circle at 82% 12%, rgba(203,217,188,0.55), transparent 38%), radial-gradient(circle at 8% 62%, rgba(199,161,90,0.08), transparent 30%)',
            }}
          />
          <div className="container-mn relative grid items-center gap-14 pb-20 pt-12 lg:grid-cols-[1.04fr_0.96fr] lg:gap-16 lg:pb-28 lg:pt-20">
            <div className="animate-fade-up">
              <Badge tone="sage" className="mb-6">
                <span className="h-1.5 w-1.5 rounded-full bg-forest-600" />
                Nairobi · Nurse-led home care
              </Badge>
              <h1 className="text-balance font-display text-[2.9rem] leading-[0.98] tracking-[-0.035em] text-forest-950 sm:text-[3.8rem] xl:text-[4.35rem]">
                Expert nursing care,
                <span className="block italic text-forest-700">in the comfort of home.</span>
              </h1>
              <p className="mt-7 max-w-xl text-[1.02rem] leading-relaxed text-muted">
                Nurture Homecare brings qualified, compassionate nursing to your door in
                Nairobi. Reliable, caring and professional support for you and your family.
              </p>
              <div className="mt-9 flex flex-wrap items-center gap-3">
                <ButtonLink to="/services" size="lg">
                  Book a home visit
                  <ArrowRight className="h-4 w-4" />
                </ButtonLink>
                <ButtonLink to="/register" size="lg" variant="secondary">
                  Create an account
                </ButtonLink>
              </div>
              <div className="mt-9 flex flex-wrap gap-x-6 gap-y-3 text-[0.82rem] text-forest-900/75">
                {['Qualified nurses', 'Private by design', 'Consent-led care'].map((item) => (
                  <span key={item} className="inline-flex items-center gap-2">
                    <Check className="h-4 w-4 text-forest-600" />
                    {item}
                  </span>
                ))}
              </div>
            </div>

            <div className="relative animate-fade-in lg:pl-4">
              <div className="absolute -left-3 -top-3 hidden h-24 w-24 rounded-full border border-forest-900/10 lg:block" />
              <div className="relative overflow-hidden rounded-[2.5rem] bg-sage-200 shadow-lift">
                <img
                  src="/images/nurse-hero.jpg"
                  alt="A Nurture Homecare nurse caring for an older woman in her Nairobi home"
                  className="h-[26rem] w-full object-cover object-center sm:h-[32rem] lg:h-[35rem]"
                  loading="eager"
                />
                <div className="absolute inset-x-0 bottom-0 h-40 bg-gradient-to-t from-forest-950/55 to-transparent" />
                <div className="absolute bottom-5 left-5 right-5 flex items-end justify-between gap-4">
                  <div className="rounded-2xl bg-bone/95 px-4 py-3 backdrop-blur">
                    <p className="text-[0.66rem] font-semibold uppercase tracking-[0.18em] text-forest-700">
                      At home, with dignity
                    </p>
                    <p className="mt-1 font-display text-lg leading-tight text-forest-950">
                      Care that fits your life.
                    </p>
                  </div>
                  <span className="hidden h-11 w-11 shrink-0 place-items-center rounded-full bg-forest-900 text-bone sm:grid">
                    <HeartPulse className="h-5 w-5" />
                  </span>
                </div>
              </div>
              <div className="absolute -right-3 top-6 hidden rounded-2xl bg-white px-4 py-3 shadow-soft ring-1 ring-forest-900/10 sm:block">
                <div className="flex items-center gap-2.5">
                  <span className="grid h-9 w-9 place-items-center rounded-full bg-sage-100 text-forest-700">
                    <MapPin className="h-4 w-4" />
                  </span>
                  <div>
                    <p className="text-[0.65rem] font-semibold uppercase tracking-[0.16em] text-muted">
                      Service area
                    </p>
                    <p className="text-sm font-semibold text-forest-950">Nairobi, Kenya</p>
                  </div>
                </div>
              </div>
            </div>
          </div>
        </section>

        {/* Trust strip */}
        <section className="border-y border-forest-950/[0.07] bg-sage-100/60">
          <div className="container-mn grid grid-cols-2 gap-6 py-7 md:grid-cols-4">
            {trustItems.map(({ icon: Icon, label }) => (
              <div key={label} className="flex items-center gap-3">
                <Icon className="h-5 w-5 shrink-0 text-forest-600" />
                <span className="text-[0.8rem] font-medium text-forest-900 sm:text-[0.86rem]">
                  {label}
                </span>
              </div>
            ))}
          </div>
        </section>

        {/* Services */}
        <section id="care" className="scroll-mt-24 py-20 lg:py-28">
          <div className="container-mn">
            <div className="flex flex-col justify-between gap-6 lg:flex-row lg:items-end">
              <div className="max-w-2xl">
                <p className="eyebrow">Nursing care at home</p>
                <h2 className="mt-3 text-balance font-display text-[2.2rem] leading-[1.08] tracking-[-0.02em] text-forest-950 sm:text-[2.9rem]">
                  Care built around the person, not the ward.
                </h2>
              </div>
              <p className="max-w-sm text-sm leading-relaxed text-muted">
                Each visit is planned, documented and delivered by a qualified nurse. You always
                know who is coming, what will happen and what it costs.
              </p>
            </div>

            <div className="mt-12 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {careServices.map((service, index) => (
                <article
                  key={service.title}
                  className="group relative overflow-hidden rounded-3xl bg-white p-7 ring-1 ring-forest-950/[0.07] transition duration-300 hover:-translate-y-1 hover:shadow-soft"
                >
                  <div className="flex items-start justify-between">
                    <span className="grid h-12 w-12 place-items-center rounded-2xl bg-sage-100 text-forest-700 transition group-hover:bg-forest-900 group-hover:text-bone">
                      <service.icon className="h-5 w-5" />
                    </span>
                    <span className="font-display text-sm text-forest-900/30">
                      0{index + 1}
                    </span>
                  </div>
                  <h3 className="mt-6 font-display text-xl text-forest-950">{service.title}</h3>
                  <p className="mt-2.5 text-[0.88rem] leading-relaxed text-muted">
                    {service.description}
                  </p>
                </article>
              ))}
            </div>
            <p className="mt-6 text-center text-[0.8rem] text-muted">
              <Link to="/services" className="font-medium text-forest-800 underline decoration-forest-300 underline-offset-4 hover:text-forest-950">
                See the live catalogue and full pricing
              </Link>
            </p>
          </div>
        </section>

        {/* Promise */}
        <section className="bg-forest-950 py-20 text-bone lg:py-24">
          <div className="container-mn">
            <div className="grid gap-12 lg:grid-cols-[0.85fr_1.15fr] lg:gap-20">
              <div>
                <p className="text-[0.7rem] font-semibold uppercase tracking-[0.24em] text-sage-300">
                  Our standard of care
                </p>
                <h2 className="mt-4 font-display text-[2.2rem] leading-[1.1] tracking-[-0.02em] sm:text-[2.75rem]">
                  Clinical professionalism.
                  <span className="block italic text-sage-300">Human warmth.</span>
                </h2>
                <p className="mt-6 max-w-md text-[0.95rem] leading-relaxed text-bone/60">
                  We believe good nursing is both precise and kind. Our model puts safety,
                  privacy and the patient's own wishes at the centre of every visit.
                </p>
                <div className="mt-8 inline-flex items-center gap-3 rounded-full border border-bone/15 px-4 py-2 text-[0.76rem] text-bone/70">
                  <Shield className="h-4 w-4 text-sage-300" />
                  Nurse-led · Consent-first · Accountable
                </div>
              </div>
              <div className="space-y-3">
                {commitments.map((item, index) => (
                  <div
                    key={item.title}
                    className="flex gap-5 rounded-3xl border border-bone/10 bg-bone/[0.04] p-6 transition hover:bg-bone/[0.07]"
                  >
                    <span className="grid h-10 w-10 shrink-0 place-items-center rounded-full bg-bone/10 font-display text-sm text-sage-300">
                      {index + 1}
                    </span>
                    <div>
                      <h3 className="font-display text-lg text-bone">{item.title}</h3>
                      <p className="mt-1.5 text-[0.87rem] leading-relaxed text-bone/60">
                        {item.body}
                      </p>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* How it works */}
        <section id="how-it-works" className="scroll-mt-24 py-20 lg:py-28">
          <div className="container-mn">
            <div className="max-w-xl">
              <p className="eyebrow">How it works</p>
              <h2 className="mt-3 font-display text-[2.2rem] leading-[1.08] tracking-[-0.02em] text-forest-950 sm:text-[2.8rem]">
                Three quiet steps to care at home.
              </h2>
            </div>
            <div className="mt-12 grid gap-5 md:grid-cols-3">
              {steps.map((step) => (
                <div key={step.number} className="relative rounded-3xl bg-white p-8 ring-1 ring-forest-950/[0.07]">
                  <span className="font-display text-4xl text-sage-400">{step.number}</span>
                  <h3 className="mt-6 font-display text-xl text-forest-950">{step.title}</h3>
                  <p className="mt-2 text-[0.88rem] leading-relaxed text-muted">{step.body}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* Safety */}
        <section id="safety" className="scroll-mt-24 pb-20 lg:pb-28">
          <div className="container-mn grid gap-4 md:grid-cols-2">
            <div className="rounded-[2rem] border border-amber-200 bg-amber-50/70 p-8">
              <div className="flex items-center gap-3">
                <span className="grid h-10 w-10 place-items-center rounded-full bg-amber-100 text-amber-800">
                  <AlertTriangle className="h-5 w-5" />
                </span>
                <p className="text-[0.7rem] font-semibold uppercase tracking-[0.18em] text-amber-800">
                  If this is an emergency
                </p>
              </div>
              <h3 className="mt-5 font-display text-2xl text-forest-950">
                Do not wait for a home visit.
              </h3>
              <p className="mt-3 text-[0.9rem] leading-relaxed text-amber-950/70">
                Chest pain, difficulty breathing, severe bleeding, a stroke or a sick newborn need
                urgent hospital care. Call <strong>999</strong> or <strong>112</strong>, or go to
                your nearest emergency department.
              </p>
            </div>
            <div className="rounded-[2rem] border border-forest-900/10 bg-white p-8">
              <div className="flex items-center gap-3">
                <span className="grid h-10 w-10 place-items-center rounded-full bg-sage-100 text-forest-700">
                  <Lock className="h-5 w-5" />
                </span>
                <p className="text-[0.7rem] font-semibold uppercase tracking-[0.18em] text-forest-700">
                  Privacy and consent
                </p>
              </div>
              <h3 className="mt-5 font-display text-2xl text-forest-950">
                Your information stays yours.
              </h3>
              <p className="mt-3 text-[0.9rem] leading-relaxed text-muted">
                Clinical records are restricted to the people involved in your care. We ask for
                your consent before treatment, and you choose who can see your information. This
                platform is designed for Kenya's Data Protection Act and Digital Health
                requirements.
              </p>
            </div>
          </div>
        </section>

        {/* Final CTA */}
        <section className="pb-20">
          <div className="container-mn">
            <div className="relative overflow-hidden rounded-[2.5rem] bg-forest-900 px-7 py-14 text-center text-bone sm:px-14 sm:py-20">
              <div
                className="pointer-events-none absolute inset-0"
                style={{
                  backgroundImage:
                    'radial-gradient(circle at 20% 20%, rgba(251,250,246,0.10), transparent 32%), radial-gradient(circle at 80% 80%, rgba(199,161,90,0.15), transparent 35%)',
                }}
              />
              <div className="relative mx-auto max-w-2xl">
                <p className="text-[0.7rem] font-semibold uppercase tracking-[0.24em] text-sage-300">
                  Care, closer to home
                </p>
                <h2 className="mt-4 font-display text-[2.3rem] leading-[1.06] tracking-[-0.02em] sm:text-[3.2rem]">
                  The nurse you need.
                  <span className="block italic text-sage-200">Where you need her.</span>
                </h2>
                <p className="mx-auto mt-5 max-w-lg text-[0.95rem] leading-relaxed text-bone/65">
                  Choose your nurse-led visit, see the full price and request a time that fits your family.
                </p>
                <div className="mt-8 flex flex-wrap justify-center gap-3">
                  <ButtonLink to="/register" variant="light" size="lg">
                    Create your account
                    <ArrowRight className="h-4 w-4" />
                  </ButtonLink>
                  <Link
                    to="/login"
                    className="inline-flex h-[3.25rem] items-center justify-center rounded-full border border-bone/25 px-7 text-[0.95rem] font-medium text-bone transition hover:bg-bone/10"
                  >
                    Sign in
                  </Link>
                </div>
              </div>
            </div>
          </div>
        </section>
      </main>
      <SiteFooter />
    </div>
  )
}
