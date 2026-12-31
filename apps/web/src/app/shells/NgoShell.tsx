import { BrandMark } from '@/components/BrandMark'
import { WorkspaceTools } from '@/components/WorkspaceTools'
import { ThemeToggle } from '@/components/ThemeToggle'
import { useState } from 'react'
import { Link, NavLink, Outlet, useNavigate, useParams } from 'react-router-dom'
import { useAuth } from '@/features/auth/AuthContext'
import { getNgoMemberships } from '@/lib/permissions'
import { Badge } from '@/components/Badge'

export function NgoShell() {
  const { user, logout } = useAuth()
  const { organizationId } = useParams<{ organizationId: string }>()
  const navigate = useNavigate()
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)

  const memberships = getNgoMemberships(user)
  const activeMembership =
    memberships.find((m) => m.organization_id === organizationId) ?? memberships[0]
  const activeOrgId = activeMembership?.organization_id ?? ''
  const isInvalidOrgRoute = Boolean(
    organizationId && !memberships.some((m) => m.organization_id === organizationId)
  )

  const navLinkClass = ({ isActive }: { isActive: boolean }) =>
    `block px-3 py-2 text-sm rounded-md transition-colors ${
      isActive
        ? 'bg-brand-soft text-brand-primary font-semibold'
        : 'text-text-secondary hover:bg-surface-subtle hover:text-text-primary'
    }`

  return (
    <div className="workspace-shell min-h-screen flex flex-col lg:flex-row bg-surface-page">
      <a href="#workspace-content" className="skip-link">Skip to main content</a>
      {/* Mobile Header */}
      <header className="lg:hidden h-16 bg-surface-card border-b border-border-default px-4 flex items-center justify-between sticky top-0 z-30">
        <Link to="/" className="inline-flex items-center min-w-0">
          <BrandMark size="sm" />
        </Link>
        <ThemeToggle />
        <button
          type="button"
          onClick={() => setMobileMenuOpen((v) => !v)}
          id="ngo-menu-toggle"
          aria-expanded={mobileMenuOpen}
          aria-controls="ngo-sidebar-nav"
          className="px-3 py-2 text-sm font-medium border border-border-default rounded-md text-text-primary hover:bg-surface-subtle"
        >
          {mobileMenuOpen ? 'Close Menu' : 'Menu'}
        </button>
      </header>

      {/* Sidebar */}
      <aside
        onKeyDown={(event) => {
          if (event.key === 'Escape') {
            setMobileMenuOpen(false)
            document.getElementById('ngo-menu-toggle')?.focus()
          }
        }}
        id="ngo-sidebar-nav"
        className={`${
          mobileMenuOpen ? 'flex' : 'hidden'
        } workspace-sidebar lg:flex flex-col w-full lg:w-[248px] bg-surface-card border-b lg:border-b-0 lg:border-r border-border-default flex-shrink-0 justify-between`}
      >
        <div>
          <div className="hidden lg:flex h-16 px-4 border-b border-border-default items-center justify-between">
            <Link to="/" className="inline-flex items-center min-w-0">
              <BrandMark size="sm" />
            </Link>
            <Badge label="NGO" variant="info" />
          </div>

          {/* Active Organization Context */}
          {memberships.length > 0 && (
            <div className="p-4 border-b border-border-default bg-surface-subtle/40">
              <p className="text-[11px] font-semibold text-text-muted uppercase tracking-wider">
                Active Organization
              </p>
              {memberships.length > 1 ? (
                <select
                  aria-label="Switch active organization"
                  value={activeOrgId}
                  onChange={(e) => {
                    setMobileMenuOpen(false)
                    navigate(`/dashboard/${e.target.value}`)
                  }}
                  className="mt-1.5 block w-full rounded-md border border-border-default bg-surface-card px-2.5 py-1.5 text-sm font-medium text-text-primary focus:border-brand-primary focus:outline-none"
                >
                  {memberships.map((m) => (
                    <option key={m.organization_id} value={m.organization_id}>
                      {m.organization_name}
                    </option>
                  ))}
                </select>
              ) : (
                <p className="mt-1 text-sm font-semibold text-text-primary">
                  {activeMembership?.organization_name}
                </p>
              )}
              {activeMembership && (
                <div className="mt-2">
                  <Badge
                    label={activeMembership.role === 'NGO_ADMIN' ? 'NGO Admin' : 'NGO Finance'}
                    variant="default"
                  />
                </div>
              )}
            </div>
          )}

          {/* Navigation */}
          {activeOrgId && (
            <nav className="p-3 space-y-1" aria-label="NGO workspace navigation">
              <NavLink
                to={`/dashboard/${activeOrgId}`}
                end
                onClick={() => setMobileMenuOpen(false)}
                className={navLinkClass}
              >
                Dashboard
              </NavLink>
              <p className="nav-group">Programs and finance</p>
              <NavLink
                to={`/dashboard/${activeOrgId}/projects`}
                onClick={() => setMobileMenuOpen(false)}
                className={navLinkClass}
              >
                Projects
              </NavLink>
              <NavLink
                to={`/dashboard/${activeOrgId}/grants`}
                onClick={() => setMobileMenuOpen(false)}
                className={navLinkClass}
              >
                Grants &amp; Funding
              </NavLink>
              <NavLink
                to={`/dashboard/${activeOrgId}/reconciliations`}
                onClick={() => setMobileMenuOpen(false)}
                className={navLinkClass}
              >
                GrantTrace Reconciliation
              </NavLink>
              <NavLink
                to={`/dashboard/${activeOrgId}/clarifications`}
                onClick={() => setMobileMenuOpen(false)}
                className={navLinkClass}
              >
                Clarification Requests
              </NavLink>
              <NavLink
                to={`/dashboard/${activeOrgId}/expenditures`}
                onClick={() => setMobileMenuOpen(false)}
                className={navLinkClass}
              >
                Expenditures
              </NavLink>
              <NavLink
                to={`/dashboard/${activeOrgId}/imports`}
                onClick={() => setMobileMenuOpen(false)}
                className={navLinkClass}
              >
                Data Ingestion &amp; Imports
              </NavLink>
              <p className="nav-group">Evidence and disclosure</p>
              <NavLink
                to={`/dashboard/${activeOrgId}/documents`}
                onClick={() => setMobileMenuOpen(false)}
                className={navLinkClass}
              >
                Documents &amp; Evidence
              </NavLink>
              <NavLink
                to={`/dashboard/${activeOrgId}/sources`}
                onClick={() => setMobileMenuOpen(false)}
                className={navLinkClass}
              >
                Source Provenance
              </NavLink>
              <NavLink
                to={`/dashboard/${activeOrgId}/disclosures`}
                onClick={() => setMobileMenuOpen(false)}
                className={navLinkClass}
              >
                Public Disclosures
              </NavLink>
              <p className="nav-group">Organization</p>
              <NavLink
                to={`/dashboard/${activeOrgId}/profile`}
                onClick={() => setMobileMenuOpen(false)}
                className={navLinkClass}
              >
                Organization Profile
              </NavLink>
              <NavLink
                to={`/dashboard/${activeOrgId}/members`}
                onClick={() => setMobileMenuOpen(false)}
                className={navLinkClass}
              >
                Team &amp; Members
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
          )}
        </div>

        {/* User Footer */}
        <div className="p-4 border-t border-border-default bg-surface-card">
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

      {/* Main content area */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Desktop Topbar */}
        <header className="hidden lg:flex min-h-16 py-3 gap-4 bg-surface-card border-b border-border-default px-6 items-center justify-between flex-shrink-0">
          <div>
            <p className="text-sm font-medium text-text-primary">
              {activeMembership?.organization_name ?? 'NGO Workspace'}
            </p>
            <p className="text-xs text-text-muted">
              Private Operational Workspace · All monetary amounts in INR (₹)
            </p>
          </div>
          <div className="flex items-center gap-3 text-xs text-text-secondary">
            <span>Signed in as {user?.display_name}</span>
          </div>
          <WorkspaceTools sidebarId="ngo-sidebar-nav" />
        </header>

        <main id="workspace-content" tabIndex={-1} className="flex-1 overflow-auto">
          <div className="max-w-content mx-auto">
            {isInvalidOrgRoute ? (
              <div className="p-6">
                <div className="rounded-lg border border-border-default bg-surface-card p-6 space-y-3">
                  <h2 className="text-h3 font-semibold text-text-primary">
                    Organization not found or unauthorized
                  </h2>
                  <p className="text-sm text-text-secondary">
                    The requested organization ID does not match any active organization membership for your account.
                  </p>
                  {activeOrgId && (
                    <Link
                      to={`/dashboard/${activeOrgId}`}
                      className="inline-block px-4 py-2 text-xs font-medium bg-brand-primary text-white rounded-md"
                    >
                      Switch to {activeMembership?.organization_name}
                    </Link>
                  )}
                </div>
              </div>
            ) : (
              <Outlet />
            )}
          </div>
        </main>
      </div>
    </div>
  )
}
