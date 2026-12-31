import { BrandMark } from '@/components/BrandMark'
import { WorkspaceTools } from '@/components/WorkspaceTools'
import { ThemeToggle } from '@/components/ThemeToggle'
import { useState } from 'react'
import { Link, NavLink, Outlet } from 'react-router-dom'
import { useAuth } from '@/features/auth/AuthContext'
import { Badge } from '@/components/Badge'

export function AdminShell() {
  const { user, logout } = useAuth()
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)

  return (
    <div className="workspace-shell min-h-screen flex flex-col lg:flex-row bg-surface-page">
      <a href="#workspace-content" className="skip-link">Skip to main content</a>
      <header className="lg:hidden h-16 bg-surface-card border-b border-border-default px-4 flex items-center justify-between sticky top-0 z-30">
        <Link to="/" className="inline-flex items-center min-w-0">
          <BrandMark size="sm" subtitle="Admin" />
        </Link>
        <ThemeToggle />
        <button
          type="button"
          onClick={() => setMobileMenuOpen((v) => !v)}
          id="admin-menu-toggle"
          aria-expanded={mobileMenuOpen}
          aria-controls="admin-sidebar-nav"
          className="px-3 py-2 text-sm font-medium border border-border-default rounded-md text-text-primary"
        >
          {mobileMenuOpen ? 'Close Menu' : 'Menu'}
        </button>
      </header>

      <aside
        onKeyDown={(event) => {
          if (event.key === 'Escape') {
            setMobileMenuOpen(false)
            document.getElementById('admin-menu-toggle')?.focus()
          }
        }}
        id="admin-sidebar-nav"
        className={`${
          mobileMenuOpen ? 'flex' : 'hidden'
        } workspace-sidebar lg:flex flex-col w-full lg:w-[248px] bg-surface-card border-b lg:border-b-0 lg:border-r border-border-default flex-shrink-0 justify-between`}
      >
        <div>
          <div className="hidden lg:flex h-16 px-4 border-b border-border-default items-center justify-between">
            <Link to="/" className="inline-flex items-center min-w-0">
              <BrandMark size="sm" />
            </Link>
            <Badge label="Admin" variant="info" />
          </div>
          <nav className="p-3 space-y-1" aria-label="Administration navigation">
            <NavLink
              to="/admin"
              end
              onClick={() => setMobileMenuOpen(false)}
              className={({ isActive }) =>
                `block px-3 py-2 text-sm rounded-md ${
                  isActive
                    ? 'bg-brand-soft text-brand-primary font-semibold'
                    : 'text-text-secondary hover:bg-surface-subtle'
                }`
              }
            >
              Users, Onboarding &amp; Roles
            </NavLink>
            <NavLink
              to="/admin/ai-ops"
              onClick={() => setMobileMenuOpen(false)}
              className={({ isActive }) =>
                `block px-3 py-2 text-sm rounded-md ${
                  isActive
                    ? 'bg-brand-soft text-brand-primary font-semibold'
                    : 'text-text-secondary hover:bg-surface-subtle'
                }`
              }
            >
              AI Operations &amp; Governance
            </NavLink>
            <NavLink
              to="/admin/integrations"
              onClick={() => setMobileMenuOpen(false)}
              className={({ isActive }) =>
                `block px-3 py-2 text-sm rounded-md ${
                  isActive
                    ? 'bg-brand-soft text-brand-primary font-semibold'
                    : 'text-text-secondary hover:bg-surface-subtle'
                }`
              }
            >
              External Integrations
            </NavLink>
            <div className="pt-3 mt-3 border-t border-border-default">
              <Link
                to="/ngos"
                className="block px-3 py-2 text-xs text-text-muted hover:text-brand-primary"
              >
                Public JANVISHWAS Portal →
              </Link>
            </div>
          </nav>
        </div>
        <div className="p-4 border-t border-border-default">
          <p className="text-xs font-medium text-text-primary truncate">{user?.display_name}</p>
          <p className="text-[11px] text-text-muted truncate">{user?.email}</p>
          <button
            type="button"
            onClick={logout}
            className="mt-2 text-xs font-medium text-link hover:underline"
          >
            Sign out
          </button>
        </div>
      </aside>

      <div className="flex-1 flex flex-col min-w-0">
        <header className="hidden lg:flex min-h-16 py-3 gap-4 bg-surface-card border-b border-border-default px-6 items-center justify-between">
          <div>
            <p className="text-sm font-medium text-text-primary">Platform Governance</p>
            <p className="text-xs text-text-muted">
              Identity provisioning, NGO onboarding &amp; reviewer scoping (no private ledger access)
            </p>
          </div>
          <WorkspaceTools sidebarId="admin-sidebar-nav" />
        </header>
        <main id="workspace-content" tabIndex={-1} className="flex-1 overflow-auto">
          <div className="max-w-content mx-auto">
            <Outlet />
          </div>
        </main>
      </div>
    </div>
  )
}
