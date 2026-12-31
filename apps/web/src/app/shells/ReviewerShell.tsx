import { BrandMark } from '@/components/BrandMark'
import { WorkspaceTools } from '@/components/WorkspaceTools'
import { ThemeToggle } from '@/components/ThemeToggle'
import { useEffect, useMemo, useState } from 'react'
import { Link, NavLink, Outlet, useLocation, useNavigate, useParams } from 'react-router-dom'
import { useAuth } from '@/features/auth/AuthContext'
import { Badge } from '@/components/Badge'

interface GroupedAssignedOrg {
  organization_id: string
  organization_name: string
  hasOrgScope: boolean
  scopes: Array<{
    scope_type: string
    grant_id: string | null
    grant_name: string | null
    project_id: string | null
    project_name: string | null
  }>
}

export function ReviewerShell() {
  const { user, logout } = useAuth()
  const { organizationId } = useParams<{ organizationId: string }>()
  const navigate = useNavigate()
  const location = useLocation()
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)

  const groupedOrgs = useMemo<GroupedAssignedOrg[]>(() => {
    const map = new Map<string, GroupedAssignedOrg>()
    for (const a of user?.reviewer_assignments ?? []) {
      let existing = map.get(a.organization_id)
      if (!existing) {
        existing = {
          organization_id: a.organization_id,
          organization_name: a.organization_name || 'Assigned Organization',
          hasOrgScope: false,
          scopes: [],
        }
        map.set(a.organization_id, existing)
      }
      if (a.scope_type === 'organization') existing.hasOrgScope = true
      existing.scopes.push({
        scope_type: a.scope_type,
        grant_id: a.grant_id,
        grant_name: a.grant_name ?? null,
        project_id: a.project_id,
        project_name: a.project_name ?? null,
      })
    }
    return Array.from(map.values()).sort((x, y) =>
      x.organization_name.localeCompare(y.organization_name)
    )
  }, [user?.reviewer_assignments])

  const [selectedOrgId, setSelectedOrgId] = useState<string>('')

  useEffect(() => {
    if (organizationId && groupedOrgs.some((o) => o.organization_id === organizationId)) {
      setSelectedOrgId(organizationId)
    } else if (!selectedOrgId && groupedOrgs.length > 0) {
      setSelectedOrgId(groupedOrgs[0].organization_id)
    }
  }, [organizationId, groupedOrgs, selectedOrgId])

  const activeOrg =
    groupedOrgs.find((o) => o.organization_id === (organizationId || selectedOrgId)) ??
    groupedOrgs[0] ??
    null
  const isInvalidOrgParam = Boolean(
    organizationId && !groupedOrgs.some((o) => o.organization_id === organizationId)
  )

  return (
    <div className="workspace-shell min-h-screen flex flex-col lg:flex-row bg-surface-page">
      <a href="#workspace-content" className="skip-link">Skip to main content</a>
      <header className="lg:hidden h-16 bg-surface-card border-b border-border-default px-4 flex items-center justify-between sticky top-0 z-30">
        <Link to="/" className="inline-flex items-center min-w-0">
          <BrandMark size="sm" subtitle="Review Workspace" />
        </Link>
        <ThemeToggle />
        <button
          type="button"
          onClick={() => setMobileMenuOpen((v) => !v)}
          id="reviewer-menu-toggle"
          aria-expanded={mobileMenuOpen}
          aria-controls="reviewer-sidebar-nav"
          className="px-3 py-2 text-sm font-medium border border-border-default rounded-md text-text-primary"
        >
          {mobileMenuOpen ? 'Close Menu' : 'Menu'}
        </button>
      </header>

      <aside
        onKeyDown={(event) => {
          if (event.key === 'Escape') {
            setMobileMenuOpen(false)
            document.getElementById('reviewer-menu-toggle')?.focus()
          }
        }}
        id="reviewer-sidebar-nav"
        className={`${
          mobileMenuOpen ? 'flex' : 'hidden'
        } workspace-sidebar lg:flex flex-col w-full lg:w-[248px] bg-surface-card border-b lg:border-b-0 lg:border-r border-border-default flex-shrink-0 justify-between`}
      >
        <div>
          <div className="hidden lg:flex h-16 px-4 border-b border-border-default items-center justify-between">
            <Link to="/" className="inline-flex items-center min-w-0">
              <BrandMark size="sm" />
            </Link>
            <Badge label="Reviewer" variant="info" />
          </div>
          <nav className="p-3 space-y-1" aria-label="Reviewer navigation">
            <NavLink
              to="/review/dashboard"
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
              Reviewer Dashboard
            </NavLink>
            <NavLink
              to="/review/cases"
              onClick={() => setMobileMenuOpen(false)}
              className={({ isActive }) =>
                `block px-3 py-2 text-sm rounded-md ${
                  isActive
                    ? 'bg-brand-soft text-brand-primary font-semibold'
                    : 'text-text-secondary hover:bg-surface-subtle'
                }`
              }
            >
              Assigned Cases
            </NavLink>
            {groupedOrgs.length > 0 && activeOrg && (
              <div className="pt-3 mt-3 border-t border-border-default px-3 space-y-2">
                <p className="text-[11px] font-semibold text-text-muted uppercase tracking-wider">
                  Assigned Organization
                </p>
                {groupedOrgs.length > 1 ? (
                  <select
                    aria-label="Select assigned organization"
                    value={activeOrg.organization_id}
                    onChange={(e) => {
                      const nextId = e.target.value
                      setSelectedOrgId(nextId)
                      setMobileMenuOpen(false)
                      navigate(`/review/organizations/${nextId}/grants`)
                    }}
                    className="block w-full rounded-md border border-border-default bg-surface-card px-2 py-1.5 text-xs font-semibold text-text-primary focus:border-brand-primary focus:outline-none"
                  >
                    {groupedOrgs.map((org) => (
                      <option key={org.organization_id} value={org.organization_id}>
                        {org.organization_name}
                      </option>
                    ))}
                  </select>
                ) : (
                  <p className="text-xs font-semibold text-text-primary leading-snug">
                    {activeOrg.organization_name}
                  </p>
                )}

                <div className="space-y-0.5 pt-1">
                  <NavLink
                    to={`/review/organizations/${activeOrg.organization_id}/grants`}
                    onClick={() => setMobileMenuOpen(false)}
                    className={({ isActive }) =>
                      `block px-2 py-1.5 text-xs rounded ${
                        isActive
                          ? 'bg-brand-soft text-brand-primary font-semibold'
                          : 'text-text-secondary hover:bg-surface-subtle'
                      }`
                    }
                  >
                    Grants
                  </NavLink>
                  <NavLink
                    to={`/review/organizations/${activeOrg.organization_id}/projects`}
                    onClick={() => setMobileMenuOpen(false)}
                    className={({ isActive }) =>
                      `block px-2 py-1.5 text-xs rounded ${
                        isActive
                          ? 'bg-brand-soft text-brand-primary font-semibold'
                          : 'text-text-secondary hover:bg-surface-subtle'
                      }`
                    }
                  >
                    Projects
                  </NavLink>
                  <NavLink
                    to={`/review/organizations/${activeOrg.organization_id}/reconciliations`}
                    onClick={() => setMobileMenuOpen(false)}
                    className={({ isActive }) =>
                      `block px-2 py-1.5 text-xs rounded ${
                        isActive
                          ? 'bg-brand-soft text-brand-primary font-semibold'
                          : 'text-text-secondary hover:bg-surface-subtle'
                      }`
                    }
                  >
                    GrantTrace Reconciliation
                  </NavLink>
                  <NavLink
                    to={`/review/organizations/${activeOrg.organization_id}/expenditures`}
                    onClick={() => setMobileMenuOpen(false)}
                    className={({ isActive }) =>
                      `block px-2 py-1.5 text-xs rounded ${
                        isActive
                          ? 'bg-brand-soft text-brand-primary font-semibold'
                          : 'text-text-secondary hover:bg-surface-subtle'
                      }`
                    }
                  >
                    Expenditures
                  </NavLink>
                  {activeOrg.hasOrgScope && (
                    <NavLink
                      to={`/review/organizations/${activeOrg.organization_id}/imports`}
                      onClick={() => setMobileMenuOpen(false)}
                      className={({ isActive }) =>
                        `block px-2 py-1.5 text-xs rounded ${
                          isActive
                            ? 'bg-brand-soft text-brand-primary font-semibold'
                            : 'text-text-secondary hover:bg-surface-subtle'
                        }`
                      }
                    >
                      Imports &amp; Ingestion
                    </NavLink>
                  )}
                  <NavLink
                    to={`/review/organizations/${activeOrg.organization_id}/documents`}
                    onClick={() => setMobileMenuOpen(false)}
                    className={({ isActive }) =>
                      `block px-2 py-1.5 text-xs rounded ${
                        isActive
                          ? 'bg-brand-soft text-brand-primary font-semibold'
                          : 'text-text-secondary hover:bg-surface-subtle'
                      }`
                    }
                  >
                    Evidence Documents
                  </NavLink>
                  <NavLink
                    to={`/review/organizations/${activeOrg.organization_id}/sources`}
                    onClick={() => setMobileMenuOpen(false)}
                    className={({ isActive }) =>
                      `block px-2 py-1.5 text-xs rounded ${
                        isActive
                          ? 'bg-brand-soft text-brand-primary font-semibold'
                          : 'text-text-secondary hover:bg-surface-subtle'
                      }`
                    }
                  >
                    Source Provenance
                  </NavLink>
                </div>
              </div>
            )}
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
            <p className="text-sm font-medium text-text-primary">
              Institutional Review Workspace
              {organizationId && activeOrg ? ` · ${activeOrg.organization_name}` : ''}
            </p>
            <p className="text-xs text-text-muted">
              Read-only scoped inspection · {location.pathname.includes('/grants') ? 'Grants' : location.pathname.includes('/reconciliations') ? 'GrantTrace Reconciliation' : location.pathname.includes('/expenditures') ? 'Expenditures' : location.pathname.includes('/documents') ? 'Evidence Documents' : location.pathname.includes('/sources') ? 'Source Provenance' : 'Assigned Queue'} · Cannot mutate NGO financial records
            </p>
          </div>
          <WorkspaceTools sidebarId="reviewer-sidebar-nav" />
        </header>
        <main id="workspace-content" tabIndex={-1} className="flex-1 overflow-auto">
          <div className="max-w-content mx-auto">
            {isInvalidOrgParam ? (
              <div className="p-6">
                <div className="rounded-lg border border-border-default bg-surface-card p-6 space-y-3">
                  <h2 className="text-h3 font-semibold text-text-primary">
                    Assigned organization not found
                  </h2>
                  <p className="text-sm text-text-secondary">
                    The requested organization identifier is invalid or outside your active reviewer assignment scope.
                  </p>
                  <Link
                    to="/review/dashboard"
                    className="inline-block px-4 py-2 text-xs font-medium bg-brand-primary text-white rounded-md"
                  >
                    Return to Reviewer Dashboard
                  </Link>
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
