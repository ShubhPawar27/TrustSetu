/**
 * Private route guard — redirects to login if not authenticated,
 * or shows a 403 Permission Denied view if authenticated without required role.
 * This is a DISPLAY guard only. Backend enforces actual authorization.
 */
import { Link, Navigate, Outlet } from 'react-router-dom'
import { useAuth } from './AuthContext'
import { hasAnyNgoRole, isPlatformAdmin, isPublicationModerator, isReviewer } from '@/lib/permissions'
import { LoadingPage } from '@/components/LoadingPage'

interface PrivateRouteProps {
  requiredRole?: 'ngo' | 'reviewer' | 'admin' | 'moderator'
}

function PermissionDenied() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-surface-page p-6">
      <div className="max-w-md w-full bg-surface-card rounded-lg border border-border-default p-6 text-center shadow-sm">
        <h1 className="text-h2 font-semibold text-danger">Access Denied (403)</h1>
        <p className="mt-2 text-sm text-text-secondary">
          Your account does not have permission to access this workspace.
        </p>
        <div className="mt-5 flex justify-center gap-3">
          <Link
            to="/"
            className="px-4 py-2 text-sm font-medium rounded-md border border-border-default text-text-primary hover:bg-surface-subtle"
          >
            Public Portal
          </Link>
        </div>
      </div>
    </div>
  )
}

export function PrivateRoute({ requiredRole }: PrivateRouteProps) {
  const { user, isLoading } = useAuth()

  if (isLoading) return <LoadingPage />
  if (!user) return <Navigate to="/login" replace />

  if (requiredRole === 'ngo' && !hasAnyNgoRole(user)) {
    return <PermissionDenied />
  }
  if (requiredRole === 'reviewer' && !isReviewer(user)) {
    return <PermissionDenied />
  }
  if (requiredRole === 'admin' && !isPlatformAdmin(user)) {
    return <PermissionDenied />
  }
  if (requiredRole === 'moderator' && !isPublicationModerator(user)) {
    return <PermissionDenied />
  }

  return <Outlet />
}
