import { Link, Outlet } from "react-router-dom"
import { useAuth } from "@/features/auth/AuthContext"
import { getNgoMemberships } from "@/lib/permissions"

export function NgoShell() {
  const { user, logout } = useAuth()
  const memberships = getNgoMemberships(user)

  return (
    <div className="min-h-screen flex bg-surface-page">
      {/* Sidebar */}
      <aside className="w-62 bg-surface-card border-r border-border-default flex-shrink-0">
        <div className="p-4 border-b border-border-default">
          <span className="text-h4 font-semibold text-brand-primary">TrustSetu360</span>
        </div>
        <nav className="p-3 space-y-1" aria-label="NGO workspace navigation">
          {memberships.map((m) => (
            <div key={m.organization_id}>
              <p className="px-3 py-1 text-xs font-semibold text-text-muted uppercase tracking-wider">
                {m.organization_name}
              </p>
              <Link to={`/dashboard/${m.organization_id}`}
                className="block px-3 py-2 text-sm text-text-secondary hover:bg-surface-subtle hover:text-text-primary rounded transition-colors">
                Dashboard
              </Link>
            </div>
          ))}
        </nav>
        <div className="absolute bottom-0 left-0 w-62 p-4 border-t border-border-default">
          <p className="text-xs text-text-muted truncate">{user?.display_name}</p>
          <button onClick={logout} className="mt-1 text-xs text-link hover:underline">Sign out</button>
        </div>
      </aside>
      {/* Main content */}
      <div className="flex-1 overflow-auto">
        <Outlet />
      </div>
    </div>
  )
}
