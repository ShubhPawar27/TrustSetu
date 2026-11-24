/**
 * Private route guard — redirects to login if not authenticated.
 * This is a DISPLAY guard only. Backend enforces actual authorization.
 */
import { Navigate, Outlet } from 'react-router-dom'
import { useAuth } from './AuthContext'
import { hasAnyNgoRole, isPlatformAdmin, isPublicationModerator, isReviewer } from '@/lib/permissions'
import { LoadingPage } from '@/components/LoadingPage'

interface PrivateRouteProps {
  requiredRole?: 'ngo' | 'reviewer' | 'admin' | 'moderator'
}

export function PrivateRoute({ requiredRole }: PrivateRouteProps) {
  const { user, isLoading } = useAuth()

  if (isLoading) return <LoadingPage />
  if (!user) return <Navigate to="/login" replace />

  if (requiredRole === 'ngo' && !hasAnyNgoRole(user)) {
    return <Navigate to="/login" replace />
  }
  if (requiredRole === 'reviewer' && !isReviewer(user)) {
    return <Navigate to="/login" replace />
  }
  if (requiredRole === 'admin' && !isPlatformAdmin(user)) {
    return <Navigate to="/login" replace />
  }
  if (requiredRole === 'moderator' && !isPublicationModerator(user)) {
    return <Navigate to="/login" replace />
  }

  return <Outlet />
}
