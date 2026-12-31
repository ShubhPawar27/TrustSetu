import { lazy, Suspense } from 'react'
import { LoadingPage } from '@/components/LoadingPage'
import { PageErrorBoundary } from '@/components/PageErrorBoundary'
import { BrowserRouter, Outlet, Route, Routes } from 'react-router-dom'
import { AuthProvider } from '@/features/auth/AuthContext'
import { PrivateRoute } from '@/features/auth/PrivateRoute'

import { PortalGuide, DisclosurePrivacy, NotFoundPage } from '@/pages/public/PortalGuide'

// Public JANVISHWAS pages
import { PublicShell } from '@/app/shells/PublicShell'
import { JanvishwasHomePage } from '@/features/janvishwas/pages/JanvishwasHomePage'
import { NgoDirectoryPage } from '@/features/janvishwas/pages/NgoDirectoryPage'
const NgoTransparencyProfilePage = lazy(() => import('@/features/janvishwas/pages/NgoTransparencyProfilePage').then(module => ({ default: module.NgoTransparencyProfilePage })))
const AskJanvishwasPage = lazy(() => import('@/features/askjanvishwas/pages/AskJanvishwasPage').then(module => ({ default: module.AskJanvishwasPage })))

// Auth pages
const LoginPage = lazy(() => import('@/pages/auth/LoginPage').then(module => ({ default: module.LoginPage })))
const PasswordResetPage = lazy(() => import('@/pages/auth/PasswordResetPage').then(module => ({ default: module.PasswordResetPage })))

// NGO workspace pages
const NgoShell = lazy(() => import('@/app/shells/NgoShell').then(module => ({ default: module.NgoShell })))
const NgoDashboard = lazy(() => import('@/pages/ngo/NgoDashboard').then(module => ({ default: module.NgoDashboard })))
const OrganizationProfile = lazy(() => import('@/pages/ngo/OrganizationProfile').then(module => ({ default: module.OrganizationProfile })))
const MembersPage = lazy(() => import('@/pages/ngo/MembersPage').then(module => ({ default: module.MembersPage })))
const ProjectsPage = lazy(() => import('@/pages/ngo/ProjectsPage').then(module => ({ default: module.ProjectsPage })))
const ProjectDetailPage = lazy(() => import('@/pages/ngo/ProjectDetailPage').then(module => ({ default: module.ProjectDetailPage })))
const GrantsPage = lazy(() => import('@/pages/ngo/GrantsPage').then(module => ({ default: module.GrantsPage })))
const GrantDetailPage = lazy(() => import('@/pages/ngo/GrantDetailPage').then(module => ({ default: module.GrantDetailPage })))
const ExpendituresPage = lazy(() => import('@/pages/ngo/ExpendituresPage').then(module => ({ default: module.ExpendituresPage })))
const ExpenditureDetailPage = lazy(() => import('@/pages/ngo/ExpenditureDetailPage').then(module => ({ default: module.ExpenditureDetailPage })))
const ImportsPage = lazy(() => import('@/pages/ngo/ImportsPage').then(module => ({ default: module.ImportsPage })))
const DocumentsPage = lazy(() => import('@/pages/ngo/DocumentsPage').then(module => ({ default: module.DocumentsPage })))
const DocumentDetailPage = lazy(() => import('@/pages/ngo/DocumentDetailPage').then(module => ({ default: module.DocumentDetailPage })))
const SourcesPage = lazy(() => import('@/pages/ngo/SourcesPage').then(module => ({ default: module.SourcesPage })))
const DisclosuresPage = lazy(() => import('@/pages/ngo/DisclosuresPage').then(module => ({ default: module.DisclosuresPage })))
const DisclosureDetailPage = lazy(() => import('@/pages/ngo/DisclosureDetailPage').then(module => ({ default: module.DisclosureDetailPage })))
const ReconciliationPage = lazy(() => import('@/pages/ngo/ReconciliationPage').then(module => ({ default: module.ReconciliationPage })))
const FindingDetailPage = lazy(() => import('@/pages/ngo/FindingDetailPage').then(module => ({ default: module.FindingDetailPage })))
const ClarificationsPage = lazy(() => import('@/pages/ngo/ClarificationsPage').then(module => ({ default: module.ClarificationsPage })))
const ClarificationDetailPage = lazy(() => import('@/pages/ngo/ClarificationDetailPage').then(module => ({ default: module.ClarificationDetailPage })))

// Reviewer pages
const ReviewerShell = lazy(() => import('@/app/shells/ReviewerShell').then(module => ({ default: module.ReviewerShell })))
const ReviewerDashboard = lazy(() => import('@/pages/reviewer/ReviewerDashboard').then(module => ({ default: module.ReviewerDashboard })))
const CaseQueue = lazy(() => import('@/pages/reviewer/CaseQueue').then(module => ({ default: module.CaseQueue })))
const CaseDetailPage = lazy(() => import('@/pages/reviewer/CaseDetailPage').then(module => ({ default: module.CaseDetailPage })))

// Admin/Moderator pages
const AdminShell = lazy(() => import('@/app/shells/AdminShell').then(module => ({ default: module.AdminShell })))
const AdminDashboard = lazy(() => import('@/pages/admin/AdminDashboard').then(module => ({ default: module.AdminDashboard })))
const AiOperationsPage = lazy(() => import('@/pages/admin/AiOperationsPage').then(module => ({ default: module.AiOperationsPage })))
const AdminIntegrationsPage = lazy(() => import('@/pages/admin/AdminIntegrationsPage').then(module => ({ default: module.AdminIntegrationsPage })))
const ModeratorShell = lazy(() => import('@/app/shells/ModeratorShell').then(module => ({ default: module.ModeratorShell })))
const ModerationQueuePage = lazy(() => import('@/pages/moderator/ModerationQueuePage').then(module => ({ default: module.ModerationQueuePage })))
const ModerationDetailPage = lazy(() => import('@/pages/moderator/ModerationDetailPage').then(module => ({ default: module.ModerationDetailPage })))

const DemoWorkspace = lazy(() => import('@/features/demo/DemoWorkspace'))

export default function App() {
  return (
    <BrowserRouter>
        <PageErrorBoundary>
        <Suspense fallback={<LoadingPage />}>
        <Routes>
          <Route path="/demo/*" element={<DemoWorkspace />} />
          <Route element={<AuthProvider><Outlet /></AuthProvider>}>
          {/* Public JANVISHWAS — no auth required */}
          <Route element={<PublicShell />}>
            <Route path="/" element={<JanvishwasHomePage />} />
            <Route path="/ngos" element={<NgoDirectoryPage />} />
            <Route path="/ngos/:organizationId" element={<NgoTransparencyProfilePage />} />
            <Route path="/guide" element={<PortalGuide />} />
            <Route path="/privacy" element={<DisclosurePrivacy />} />
            <Route path="*" element={<NotFoundPage />} />
            <Route path="/ask" element={<AskJanvishwasPage />} />
          </Route>

          {/* Auth */}
          <Route path="/login" element={<LoginPage />} />
          <Route path="/reset-password" element={<PasswordResetPage />} />

          {/* NGO workspace — requires auth and NGO membership */}
          <Route element={<PrivateRoute requiredRole="ngo" />}>
            <Route element={<NgoShell />}>
              <Route path="/dashboard" element={<NgoDashboard />} />
              <Route path="/dashboard/:organizationId" element={<NgoDashboard />} />
              <Route path="/dashboard/profile" element={<OrganizationProfile />} />
              <Route path="/dashboard/:organizationId/profile" element={<OrganizationProfile />} />
              <Route path="/dashboard/members" element={<MembersPage />} />
              <Route path="/dashboard/:organizationId/members" element={<MembersPage />} />
              <Route path="/dashboard/:organizationId/projects" element={<ProjectsPage />} />
              <Route path="/dashboard/:organizationId/projects/:projectId" element={<ProjectDetailPage />} />
              <Route path="/dashboard/:organizationId/grants" element={<GrantsPage />} />
              <Route path="/dashboard/:organizationId/grants/:grantId" element={<GrantDetailPage />} />
              <Route path="/dashboard/:organizationId/reconciliations" element={<ReconciliationPage />} />
              <Route path="/dashboard/:organizationId/grants/:grantId/reconciliations" element={<ReconciliationPage />} />
              <Route path="/dashboard/:organizationId/reconciliations/:runId/findings/:findingId" element={<FindingDetailPage />} />
              <Route path="/dashboard/:organizationId/clarifications" element={<ClarificationsPage />} />
              <Route path="/dashboard/:organizationId/clarifications/:caseId" element={<ClarificationDetailPage />} />
              <Route path="/dashboard/:organizationId/expenditures" element={<ExpendituresPage />} />
              <Route path="/dashboard/:organizationId/expenditures/:expenditureId" element={<ExpenditureDetailPage />} />
              <Route path="/dashboard/:organizationId/imports" element={<ImportsPage />} />
              <Route path="/dashboard/:organizationId/documents" element={<DocumentsPage />} />
              <Route path="/dashboard/:organizationId/documents/:documentId" element={<DocumentDetailPage />} />
              <Route path="/dashboard/:organizationId/sources" element={<SourcesPage />} />
              <Route path="/dashboard/:organizationId/disclosures" element={<DisclosuresPage />} />
              <Route path="/dashboard/:organizationId/disclosures/:snapshotId" element={<DisclosureDetailPage />} />
            </Route>
          </Route>

          {/* Reviewer workspace */}
          <Route element={<PrivateRoute requiredRole="reviewer" />}>
            <Route element={<ReviewerShell />}>
              <Route path="/review/dashboard" element={<ReviewerDashboard />} />
              <Route path="/review/cases" element={<CaseQueue />} />
              <Route path="/review/cases/:caseId" element={<CaseDetailPage />} />
              <Route path="/review/organizations/:organizationId/projects" element={<ProjectsPage />} />
              <Route path="/review/organizations/:organizationId/projects/:projectId" element={<ProjectDetailPage />} />
              <Route path="/review/organizations/:organizationId/grants" element={<GrantsPage />} />
              <Route path="/review/organizations/:organizationId/grants/:grantId" element={<GrantDetailPage />} />
              <Route path="/review/organizations/:organizationId/reconciliations" element={<ReconciliationPage />} />
              <Route path="/review/organizations/:organizationId/grants/:grantId/reconciliations" element={<ReconciliationPage />} />
              <Route path="/review/organizations/:organizationId/reconciliations/:runId/findings/:findingId" element={<FindingDetailPage />} />
              <Route path="/review/organizations/:organizationId/expenditures" element={<ExpendituresPage />} />
              <Route path="/review/organizations/:organizationId/expenditures/:expenditureId" element={<ExpenditureDetailPage />} />
              <Route path="/review/organizations/:organizationId/imports" element={<ImportsPage />} />
              <Route path="/review/organizations/:organizationId/documents" element={<DocumentsPage />} />
              <Route path="/review/organizations/:organizationId/documents/:documentId" element={<DocumentDetailPage />} />
              <Route path="/review/organizations/:organizationId/sources" element={<SourcesPage />} />
            </Route>
          </Route>

          {/* Admin / Moderator */}
          <Route element={<PrivateRoute requiredRole="admin" />}>
            <Route element={<AdminShell />}>
              <Route path="/admin" element={<AdminDashboard />} />
              <Route path="/admin/ai-ops" element={<AiOperationsPage />} />
              <Route path="/admin/integrations" element={<AdminIntegrationsPage />} />
            </Route>
          </Route>

          <Route element={<PrivateRoute requiredRole="moderator" />}>
            <Route element={<ModeratorShell />}>
              <Route path="/moderation/disclosures" element={<ModerationQueuePage />} />
              <Route path="/moderation/disclosures/:snapshotId" element={<ModerationDetailPage />} />
            </Route>
          </Route>


          </Route>
        </Routes>
        </Suspense>
        </PageErrorBoundary>
    </BrowserRouter>
  )
}
