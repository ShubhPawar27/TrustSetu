import { BrandMark } from '@/components/BrandMark'
import { WorkspaceTools } from '@/components/WorkspaceTools'
import { ThemeToggle } from '@/components/ThemeToggle'
import { useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '@/features/auth/AuthContext'
import { Badge } from '@/components/Badge'

export function ModeratorShell() {
  const { user, logout } = useAuth()
  const navigate = useNavigate()
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)

  const navLinkClass = ({ isActive }: { isActive: boolean }) =>
    `block px-3 py-2 text-sm rounded-md transition-colors ${
      isActive
        ? 'bg-brand-soft text-brand-primary font-semibold'
        : 'text-text-secondary hover:bg-surface-subtle hover:text-text-primary'
    }`

  return (
    <div className="workspace-shell min-h-screen flex flex-col lg:flex-row bg-surface-page">
      <a href="#workspace-content" className="skip-link">Skip to main content</a>
      <header className="lg:hidden h-16 bg-surface-card border-b border-border-default px-4 flex items-center justify-between sticky top-0 z-30">
        <Link to="/" className="inline-flex items-center min-w-0">
          <BrandMark size="sm" subtitle="Moderation" />
        </Link>
        <ThemeToggle />
        <button
          type="button"
          onClick={() => setMobileMenuOpen((v) => !v)}
          id="moderator-menu-toggle"
          aria-expanded={mobileMenuOpen}
          aria-controls="moderator-sidebar-nav"
          className="px-3 py-2 text-sm font-medium border border-border-default rounded-md text-text-primary hover:bg-surface-subtle"
        >
          {mobileMenuOpen ? 'Close Menu' : 'Menu'}
        </button>
      </header>

      <aside
        onKeyDown={(event) => {
          if (event.key === 'Escape') {
            setMobileMenuOpen(false)
            document.getElementById('moderator-menu-toggle')?.focus()
          }
        }}
        id="moderator-sidebar-nav"
        className={`${
          mobileMenuOpen ? 'flex' : 'hidden'
        } workspace-sidebar lg:flex flex-col w-full lg:w-[248px] bg-surface-card border-b lg:border-b-0 lg:border-r border-border-default flex-shrink-0 justify-between`}
      >
        <div>
          <div className="hidden lg:flex h-16 px-4 border-b border-border-default items-center justify-between">
            <Link to="/" className="inline-flex items-center min-w-0">
              <BrandMark size="sm" />
            </Link>
            <Badge label="Moderator" variant="info" />
          </div>

          <div className="p-4 border-b border-border-default bg-surface-subtle/40">
            <p className="text-[11px] font-semibold text-text-muted uppercase tracking-wider">
              Publication Governance
            </p>
            <p className="mt-1 text-xs text-text-secondary">
              Moderators verify privacy rules, source provenance, and snapshot diffs before public
              release.
            </p>
          </div>

          <nav className="p-3 space-y-1" aria-label="Publication moderation navigation">
            <NavLink
              to="/moderation/disclosures"
              onClick={() => setMobileMenuOpen(false)}
              className={navLinkClass}
            >
              Moderation Queue
            </NavLink>
            <div className="pt-3 mt-3 border-t border-border-default">
              <Link
                to="/ngos"
                className="block px-3 py-2 text-xs text-text-muted hover:text-brand-primary transition-colors"
              >
                View Public JANVISHWAS Portal →
              </Link>
            </div>
          </nav>
        </div>

        <div className="p-4 border-t border-border-default bg-surface-card">
          <div className="mb-3">
            <p className="text-sm font-medium text-text-primary truncate">
              {user?.display_name ?? 'Publication Moderator'}
            </p>
            <p className="text-xs text-text-muted truncate">{user?.email}</p>
          </div>
          <button
            type="button"
            onClick={async () => {
              await logout()
              navigate('/login')
            }}
            className="w-full px-3 py-1.5 text-xs font-medium border border-border-default rounded-md text-text-secondary hover:bg-surface-subtle hover:text-text-primary transition-colors"
          >
            Sign Out
          </button>
        </div>
      </aside>

      <div className="flex-1 min-w-0">
        <header className="hidden lg:flex items-center justify-between px-6 min-h-16 bg-surface-card border-b border-border-default">
          <span className="font-medium">Publication moderation</span>
          <WorkspaceTools sidebarId="moderator-sidebar-nav" />
        </header>
      <main id="workspace-content" tabIndex={-1} className="flex-1 min-w-0 p-4 sm:p-6 lg:p-8 max-w-content">
        <Outlet />
      </main>
      </div>
    </div>
  )
}
