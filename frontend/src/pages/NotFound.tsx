import { ButtonLink, Logo } from '../components/ui'

export default function NotFound() {
  return (
    <div className="flex min-h-screen flex-col bg-bone">
      <div className="container-mn flex h-20 items-center">
        <Logo />
      </div>
      <div className="flex flex-1 items-center justify-center px-5 pb-20">
        <div className="max-w-md text-center">
          <p className="font-display text-[5rem] leading-none text-sage-400">404</p>
          <h1 className="mt-4 font-display text-3xl text-forest-950">This page is not here.</h1>
          <p className="mt-3 text-sm leading-relaxed text-muted">
            The link may be old, or the page may have moved. Your account and records are
            unaffected.
          </p>
          <div className="mt-8 flex justify-center gap-3">
            <ButtonLink to="/">Back home</ButtonLink>
            <ButtonLink to="/app" variant="secondary">
              Open portal
            </ButtonLink>
          </div>
        </div>
      </div>
    </div>
  )
}
