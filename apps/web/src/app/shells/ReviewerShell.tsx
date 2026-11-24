import { Link, Outlet } from "react-router-dom"
import { useAuth } from "@/features/auth/AuthContext"

export function ReviewerShell() {
  const { user, logout } = useAuth()
  return (
    <div className="min-h-screen flex bg-surface-page">
      <aside className="w-62 bg-surface-card border-r border-border-default">
        <div className="p-4 border-b border-border-default">
          <span className="text-h4 font-semibold text-brand-primary">Review Workspace</span>
        </div>
        <nav className="p-3 space-y-1">
          <Link to="/review/cases" className="block px-3 py-2 text-sm text-text-secondary hover:bg-surface-subtle rounded">
            Assigned Cases
          </Link>
        </nav>
        <div className="absolute bottom-0 left-0 w-62 p-4 border-t border-border-default">
          <p className="text-xs text-text-muted">{user?.display_name}</p>
          <button onClick={logout} className="mt-1 text-xs text-link hover:underline">Sign out</button>
        </div>
      </aside>
      <div className="flex-1 overflow-auto"><Outlet /></div>
    </div>
  )
}
