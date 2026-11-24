import { Link, Outlet } from "react-router-dom"

export function PublicShell() {
  return (
    <div className="min-h-screen flex flex-col bg-surface-page">
      <header className="bg-surface-card border-b border-border-default sticky top-0 z-10">
        <div className="max-w-content mx-auto px-4 h-16 flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2">
            <span className="text-h4 font-semibold text-brand-primary">JANVISHWAS</span>
            <span className="hidden sm:block text-xs text-text-muted border-l border-border-default pl-2">
              NGO Transparency Portal
            </span>
          </Link>
          <nav className="flex items-center gap-4">
            <Link to="/ngos" className="text-sm text-text-secondary hover:text-brand-primary transition-colors">
              Explore NGOs
            </Link>
            <Link to="/login" className="text-sm font-medium text-brand-primary hover:text-brand-hover">
              Sign in
            </Link>
          </nav>
        </div>
        {/* Important: No government endorsement implied */}
        <div className="bg-brand-soft border-t border-brand-primary/10 px-4 py-1">
          <p className="max-w-content mx-auto text-xs text-text-muted">
            This is a research prototype. Published information is NGO-submitted and independently reviewed where indicated.
            It does not constitute government certification or legal compliance verification.
          </p>
        </div>
      </header>
      <main className="flex-1">
        <Outlet />
      </main>
      <footer className="bg-surface-card border-t border-border-default py-6 px-4">
        <div className="max-w-content mx-auto text-sm text-text-muted">
          <p>TrustSetu360 × JANVISHWAS — NGO Accountability and Public Transparency Platform</p>
          <p className="mt-1 text-xs">Not an official government service. See source metadata for information provenance.</p>
        </div>
      </footer>
    </div>
  )
}
