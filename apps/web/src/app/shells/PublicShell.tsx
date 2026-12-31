import { BrandMark, TRUSTSETU_TAGLINE } from '@/components/BrandMark'
import { ThemeToggle } from '@/components/ThemeToggle'
import { useEffect, useState } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router-dom'

export function PublicShell() {
  const [open, setOpen] = useState(false)
  const { pathname } = useLocation()
  useEffect(() => {
    setOpen(false)
    window.scrollTo(0, 0)
  }, [pathname])

  return (
    <div className="public-shell min-h-screen flex flex-col">
      <a href="#main-content" className="skip-link">Skip to main content</a>
      <header className="portal-header" onKeyDown={event => {
        if (open && event.key === 'Escape') {
          setOpen(false)
          document.getElementById('public-menu-toggle')?.focus()
        }
      }}>
        <div className="portal-container portal-bar">
          <Link to="/" className="portal-brand shrink-0">
            <BrandMark size="md" subtitle="JANVISHWAS Transparency Portal" />
          </Link>
          <div className="portal-controls">
            <ThemeToggle />
            <button
              id="public-menu-toggle"
              type="button"
              className="menu-toggle"
              aria-controls="public-menu"
              aria-expanded={open}
              onClick={() => setOpen(!open)}
            >
              {open ? 'Close menu' : 'Menu'}
            </button>
          </div>
          <nav id="public-menu" data-open={open} aria-label="Public portal navigation" onClick={() => setOpen(false)}>
            <NavLink end to="/">Overview</NavLink>
            <NavLink to="/ngos">Explore NGOs</NavLink>
            <NavLink to="/ask">Ask JANVISHWAS</NavLink>
            <NavLink to="/guide">Reader’s guide</NavLink>
            <Link className="portal-action" to="/login">Workspace sign in</Link>
          </nav>
        </div>
      </header>
      <main id="main-content" tabIndex={-1} className="flex-1 min-w-0 focus:outline-none"><Outlet /></main>
      <footer className="portal-footer">
        <div className="portal-container">
          <div>
            <Link className="portal-brand" to="/">
              <BrandMark size="sm" />
            </Link>
            <p className="font-medium text-text-primary">{TRUSTSETU_TAGLINE}</p>
            <p>TrustSetu public disclosure portal (JANVISHWAS). Independent of government certification.</p>
          </div>
          <nav aria-label="Footer">
            <Link to="/ngos">Explore NGOs</Link>
            <Link to="/ask">Ask JANVISHWAS</Link>
            <Link to="/guide">Reader’s guide &amp; FAQ</Link>
            <Link to="/privacy">Disclosure privacy</Link>
            <Link to="/login">Workspace access</Link>
          </nav>
        </div>
      </footer>
    </div>
  )
}
