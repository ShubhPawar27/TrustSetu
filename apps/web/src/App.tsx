import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { AuthProvider } from '@/features/auth/AuthContext'
import { PrivateRoute } from '@/features/auth/PrivateRoute'

// Public JANVISHWAS pages
import { PublicShell } from '@/app/shells/PublicShell'
import { NgoDirectory } from '@/pages/public/NgoDirectory'
import { NgoTransparency } from '@/pages/public/NgoTransparency'

// Auth pages
import { LoginPage } from '@/pages/auth/LoginPage'

// NGO workspace pages (stubs — implemented in later phases)
import { NgoShell } from '@/app/shells/NgoShell'
import { NgoDashboard } from '@/pages/ngo/NgoDashboard'

// Reviewer pages (stubs)
import { ReviewerShell } from '@/app/shells/ReviewerShell'
import { CaseQueue } from '@/pages/reviewer/CaseQueue'

// Admin/Moderator pages (stubs)
import { AdminShell } from '@/app/shells/AdminShell'
import { RoleAssignments } from '@/pages/admin/RoleAssignments'

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          {/* Public JANVISHWAS — no auth required */}
          <Route element={<PublicShell />}>
            <Route path="/" element={<NgoDirectory />} />
            <Route path="/ngos" element={<NgoDirectory />} />
            <Route path="/ngos/:organizationId" element={<NgoTransparency />} />
          </Route>

          {/* Auth */}
          <Route path="/login" element={<LoginPage />} />

          {/* NGO workspace — requires auth and NGO membership */}
          <Route element={<PrivateRoute requiredRole="ngo" />}>
            <Route element={<NgoShell />}>
              <Route path="/dashboard" element={<NgoDashboard />} />
              <Route path="/dashboard/:organizationId" element={<NgoDashboard />} />
              {/* Additional NGO routes added in later phases */}
            </Route>
          </Route>

          {/* Reviewer workspace */}
          <Route element={<PrivateRoute requiredRole="reviewer" />}>
            <Route element={<ReviewerShell />}>
              <Route path="/review/cases" element={<CaseQueue />} />
            </Route>
          </Route>

          {/* Admin / Moderator */}
          <Route element={<PrivateRoute requiredRole="admin" />}>
            <Route element={<AdminShell />}>
              <Route path="/admin" element={<RoleAssignments />} />
            </Route>
          </Route>

          {/* Catch-all */}
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  )
}
