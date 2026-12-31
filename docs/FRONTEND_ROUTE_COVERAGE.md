# TrustSetu frontend route coverage

The React Router entry point declares 52 named live patterns and one fallback. They resolve to 36 distinct page views across 18 functional modules. Reviewer inspection reuses the same financial and evidence screens under an assignment-scoped shell.

## Page checklist

Each checked row received shared or page-specific presentation work and a browser route check. Detail records, organization membership and available actions remain server-defined. The route check includes unavailable-resource states when a fixture lacks the requested record.

| Checked | Route | Page source | Module | Access |
|---|---|---|---|---|
| Yes | `/` | [JanvishwasHomePage](../apps/web/src/features/janvishwas/pages/JanvishwasHomePage.tsx) | Public directory and guidance | Public |
| Yes | `/ngos` | [NgoDirectoryPage](../apps/web/src/features/janvishwas/pages/NgoDirectoryPage.tsx) | Public directory and guidance | Public |
| Yes | `/ngos/:organizationId` | [NgoTransparencyProfilePage](../apps/web/src/features/janvishwas/pages/NgoTransparencyProfilePage.tsx) | Public transparency profiles | Public |
| Yes | `/guide` | [PortalGuide](../apps/web/src/pages/public/PortalGuide.tsx) | Public directory and guidance | Public |
| Yes | `/privacy` | [DisclosurePrivacy](../apps/web/src/pages/public/PortalGuide.tsx) | Public directory and guidance | Public |
| Yes | `*` | [NotFoundPage](../apps/web/src/pages/public/PortalGuide.tsx) | Public directory and guidance | Public |
| Yes | `/ask` | [AskJanvishwasPage](../apps/web/src/features/askjanvishwas/pages/AskJanvishwasPage.tsx) | Public questions and citations | Public |
| Yes | `/login` | [LoginPage](../apps/web/src/pages/auth/LoginPage.tsx) | Authentication and recovery | Public |
| Yes | `/reset-password` | [PasswordResetPage](../apps/web/src/pages/auth/PasswordResetPage.tsx) | Authentication and recovery | Public |
| Yes | `/dashboard` | [NgoDashboard](../apps/web/src/pages/ngo/NgoDashboard.tsx) | NGO financial overview | NGO membership |
| Yes | `/dashboard/:organizationId` | [NgoDashboard](../apps/web/src/pages/ngo/NgoDashboard.tsx) | NGO financial overview | NGO membership |
| Yes | `/dashboard/profile` | [OrganizationProfile](../apps/web/src/pages/ngo/OrganizationProfile.tsx) | Organization and membership | NGO membership |
| Yes | `/dashboard/:organizationId/profile` | [OrganizationProfile](../apps/web/src/pages/ngo/OrganizationProfile.tsx) | Organization and membership | NGO membership |
| Yes | `/dashboard/members` | [MembersPage](../apps/web/src/pages/ngo/MembersPage.tsx) | Organization and membership | NGO membership |
| Yes | `/dashboard/:organizationId/members` | [MembersPage](../apps/web/src/pages/ngo/MembersPage.tsx) | Organization and membership | NGO membership |
| Yes | `/dashboard/:organizationId/projects` | [ProjectsPage](../apps/web/src/pages/ngo/ProjectsPage.tsx) | Projects and milestones | NGO membership |
| Yes | `/dashboard/:organizationId/projects/:projectId` | [ProjectDetailPage](../apps/web/src/pages/ngo/ProjectDetailPage.tsx) | Projects and milestones | NGO membership |
| Yes | `/dashboard/:organizationId/grants` | [GrantsPage](../apps/web/src/pages/ngo/GrantsPage.tsx) | Grants, receipts and allocations | NGO membership |
| Yes | `/dashboard/:organizationId/grants/:grantId` | [GrantDetailPage](../apps/web/src/pages/ngo/GrantDetailPage.tsx) | Grants, receipts and allocations | NGO membership |
| Yes | `/dashboard/:organizationId/reconciliations` | [ReconciliationPage](../apps/web/src/pages/ngo/ReconciliationPage.tsx) | GrantTrace reconciliation | NGO membership |
| Yes | `/dashboard/:organizationId/grants/:grantId/reconciliations` | [ReconciliationPage](../apps/web/src/pages/ngo/ReconciliationPage.tsx) | GrantTrace reconciliation | NGO membership |
| Yes | `/dashboard/:organizationId/reconciliations/:runId/findings/:findingId` | [FindingDetailPage](../apps/web/src/pages/ngo/FindingDetailPage.tsx) | GrantTrace reconciliation | NGO membership |
| Yes | `/dashboard/:organizationId/clarifications` | [ClarificationsPage](../apps/web/src/pages/ngo/ClarificationsPage.tsx) | Review cases and clarification | NGO membership |
| Yes | `/dashboard/:organizationId/clarifications/:caseId` | [ClarificationDetailPage](../apps/web/src/pages/ngo/ClarificationDetailPage.tsx) | Review cases and clarification | NGO membership |
| Yes | `/dashboard/:organizationId/expenditures` | [ExpendituresPage](../apps/web/src/pages/ngo/ExpendituresPage.tsx) | Expenditure ledger | NGO membership |
| Yes | `/dashboard/:organizationId/expenditures/:expenditureId` | [ExpenditureDetailPage](../apps/web/src/pages/ngo/ExpenditureDetailPage.tsx) | Expenditure ledger | NGO membership |
| Yes | `/dashboard/:organizationId/imports` | [ImportsPage](../apps/web/src/pages/ngo/ImportsPage.tsx) | CSV imports | NGO membership |
| Yes | `/dashboard/:organizationId/documents` | [DocumentsPage](../apps/web/src/pages/ngo/DocumentsPage.tsx) | Evidence and versions | NGO membership |
| Yes | `/dashboard/:organizationId/documents/:documentId` | [DocumentDetailPage](../apps/web/src/pages/ngo/DocumentDetailPage.tsx) | Evidence and versions | NGO membership |
| Yes | `/dashboard/:organizationId/sources` | [SourcesPage](../apps/web/src/pages/ngo/SourcesPage.tsx) | Source provenance | NGO membership |
| Yes | `/dashboard/:organizationId/disclosures` | [DisclosuresPage](../apps/web/src/pages/ngo/DisclosuresPage.tsx) | Disclosure and publication | NGO membership |
| Yes | `/dashboard/:organizationId/disclosures/:snapshotId` | [DisclosureDetailPage](../apps/web/src/pages/ngo/DisclosureDetailPage.tsx) | Disclosure and publication | NGO membership |
| Yes | `/review/dashboard` | [ReviewerDashboard](../apps/web/src/pages/reviewer/ReviewerDashboard.tsx) | Review cases and clarification | Assigned reviewer |
| Yes | `/review/cases` | [CaseQueue](../apps/web/src/pages/reviewer/CaseQueue.tsx) | Review cases and clarification | Assigned reviewer |
| Yes | `/review/cases/:caseId` | [CaseDetailPage](../apps/web/src/pages/reviewer/CaseDetailPage.tsx) | Review cases and clarification | Assigned reviewer |
| Yes | `/review/organizations/:organizationId/projects` | [ProjectsPage](../apps/web/src/pages/ngo/ProjectsPage.tsx) | Projects and milestones | Assigned reviewer |
| Yes | `/review/organizations/:organizationId/projects/:projectId` | [ProjectDetailPage](../apps/web/src/pages/ngo/ProjectDetailPage.tsx) | Projects and milestones | Assigned reviewer |
| Yes | `/review/organizations/:organizationId/grants` | [GrantsPage](../apps/web/src/pages/ngo/GrantsPage.tsx) | Grants, receipts and allocations | Assigned reviewer |
| Yes | `/review/organizations/:organizationId/grants/:grantId` | [GrantDetailPage](../apps/web/src/pages/ngo/GrantDetailPage.tsx) | Grants, receipts and allocations | Assigned reviewer |
| Yes | `/review/organizations/:organizationId/reconciliations` | [ReconciliationPage](../apps/web/src/pages/ngo/ReconciliationPage.tsx) | GrantTrace reconciliation | Assigned reviewer |
| Yes | `/review/organizations/:organizationId/grants/:grantId/reconciliations` | [ReconciliationPage](../apps/web/src/pages/ngo/ReconciliationPage.tsx) | GrantTrace reconciliation | Assigned reviewer |
| Yes | `/review/organizations/:organizationId/reconciliations/:runId/findings/:findingId` | [FindingDetailPage](../apps/web/src/pages/ngo/FindingDetailPage.tsx) | GrantTrace reconciliation | Assigned reviewer |
| Yes | `/review/organizations/:organizationId/expenditures` | [ExpendituresPage](../apps/web/src/pages/ngo/ExpendituresPage.tsx) | Expenditure ledger | Assigned reviewer |
| Yes | `/review/organizations/:organizationId/expenditures/:expenditureId` | [ExpenditureDetailPage](../apps/web/src/pages/ngo/ExpenditureDetailPage.tsx) | Expenditure ledger | Assigned reviewer |
| Yes | `/review/organizations/:organizationId/imports` | [ImportsPage](../apps/web/src/pages/ngo/ImportsPage.tsx) | CSV imports | Assigned reviewer |
| Yes | `/review/organizations/:organizationId/documents` | [DocumentsPage](../apps/web/src/pages/ngo/DocumentsPage.tsx) | Evidence and versions | Assigned reviewer |
| Yes | `/review/organizations/:organizationId/documents/:documentId` | [DocumentDetailPage](../apps/web/src/pages/ngo/DocumentDetailPage.tsx) | Evidence and versions | Assigned reviewer |
| Yes | `/review/organizations/:organizationId/sources` | [SourcesPage](../apps/web/src/pages/ngo/SourcesPage.tsx) | Source provenance | Assigned reviewer |
| Yes | `/admin` | [AdminDashboard](../apps/web/src/pages/admin/AdminDashboard.tsx) | Identity administration | Platform admin |
| Yes | `/admin/ai-ops` | [AiOperationsPage](../apps/web/src/pages/admin/AiOperationsPage.tsx) | AI governance | Platform admin |
| Yes | `/admin/integrations` | [AdminIntegrationsPage](../apps/web/src/pages/admin/AdminIntegrationsPage.tsx) | External integrations | Platform admin |
| Yes | `/moderation/disclosures` | [ModerationQueuePage](../apps/web/src/pages/moderator/ModerationQueuePage.tsx) | Disclosure and publication | Publication moderator |
| Yes | `/moderation/disclosures/:snapshotId` | [ModerationDetailPage](../apps/web/src/pages/moderator/ModerationDetailPage.tsx) | Disclosure and publication | Publication moderator |

## Workflow dependencies

The entry point mounts React Query. Live routes mount the existing session provider and role guards. Public disclosure screens read the JANVISHWAS API. Private pages use the Axios service layer with session cookies and the existing CSRF interceptor. Each row lists representative UI and service dependencies from the working tree.

| Module | PRD or extension | Controls and data |
|---|---|---|
| Public directory and guidance | FR-09 | PublicNgoCard, PublicSearchFilters, public NGO query hooks |
| Public transparency profiles | FR-10 | AskAssistantPanel, public NGO query hooks |
| Public questions and citations | Existing extension | AskAssistantPanel |
| Authentication and recovery | FR-01 | authApi, session context |
| NGO financial overview | FR-04/06/12 | DataTable, ErrorPanel, FinancialChart, FinancialMetricTile, organizationsApi, session context |
| Organization and membership | FR-01/02 | ErrorPanel, Modal, organizationsApi, session context |
| Projects and milestones | FR-05 | DataTable, EntityEvidenceSection, ErrorPanel, FinancialMetricTile, Modal, Pagination, milestonesApi, projectsApi, reportsApi, session context |
| Grants, receipts and allocations | FR-04/05 | DataTable, EntityEvidenceSection, ErrorPanel, FinancialChart, FinancialMetricTile, Modal, Pagination, allocationsApi, grantsApi, projectsApi, receiptsApi, reportsApi, session context |
| Expenditure ledger | FR-06 | DataTable, EntityEvidenceSection, ErrorPanel, FinancialMetricTile, Modal, Pagination, expendituresApi, grantsApi, projectsApi, session context |
| CSV imports | FR-06 | DataTable, ErrorPanel, FinancialMetricTile, Pagination, importsApi, organizationsApi, session context |
| Evidence and versions | FR-03 | DataTable, ErrorPanel, FileUpload, Modal, Pagination, ProofExtractPanel, SourceBadge, documentsApi, evidenceLinksApi, grantsApi, projectsApi, sourcesApi, session context |
| Source provenance | FR-03/10 | DataTable, ErrorPanel, Modal, Pagination, SourceBadge, documentsApi, sourcesApi, session context |
| GrantTrace reconciliation | FR-07 | DataTable, ErrorPanel, FinancialMetricTile, Modal, Pagination, grantsApi, reconciliationApi, session context |
| Review cases and clarification | FR-08 | DataTable, ErrorPanel, FinancialMetricTile, Modal, Pagination, documentsApi, ngoClarificationsApi, reportsApi, reviewCasesApi, session context |
| Disclosure and publication | FR-11 | ErrorPanel, Modal, PublicSnapshotPreview, SourceBadge, disclosuresApi, moderationApi, session context |
| Identity administration | FR-01/12 | Modal, adminApi, adminReviewCasesApi, organizationsApi, session context |
| AI governance | Existing extension | ErrorPanel, Modal, aiOpsApi |
| External integrations | Existing extension | ErrorPanel, integrationsApi |

## Design audit and delivery

| Area | Finding and implementation |
|---|---|
| Public portal | Linked the simulation from the footer, integrated the shared palette and theme control, tightened mobile hero sizing and gave profile links NGO-specific accessible names. |
| Authentication | Made the sign-in purpose explicit and kept the reset forms, field constraints, visibility toggles and account routing. |
| All four private shells | Added a desktop navigation toggle, mobile and desktop theme controls, and consistent content and navigation surfaces. Grouped NGO destinations by workflow. |
| Finance and evidence | Shared headers retain scope and source information. Financial charts now preserve unavailable expenditure separately from a reported zero. Several list pages suppress empty claims after a failed load. |
| Identity and publication | Reused the focus-trapping modal for provisioning, reviewer assignment, member assignment, draft creation, submission and publication approval. Associated previously unbound form labels with inputs. |
| Administration | Section buttons wrap and announce their selected state. Feedback uses semantic status and alert roles. |

## Simulated workspace

All 30 demo routes render outside the live session provider. Records, notification state and profile selections are held in React memory. Only the theme preference can persist in local storage.

| Routes | Interaction |
|---|---|
| `/demo`, `/demo/about`, `/demo/features`, `/demo/how-it-works`, `/demo/services`, `/demo/privacy`, `/demo/terms`, `/demo/faq` | Public guide, workspace entry, and expandable answers. |
| `/demo/verify`, `/demo/contact` | Look up a fictional ID or preview a sample message. |
| `/demo/login`, `/demo/register`, `/demo/forgot-password` | Choose a fictional profile and read password help. |
| `/demo/dashboard` | Session record counts and activity. |
| `/demo/dashboard/{verifications,organizations,requests}` | Search, status filters, sorting and pagination. Each collection also has `/new` and `/:id` for creation and editing. |
| `/demo/dashboard/{documents,reports,users,activity,notifications,profile,settings}` | Sample document register, calculated reports, participants, history, notifications and session preferences. |

## Verification scope

Browser layout checks use widths of 360, 390, 768, 1024, 1440 and 1920 CSS pixels. Synthetic identities and controlled API failures exercise error layouts. Separate checks use real cookie sessions and seeded disposable PostgreSQL and MinIO services. API integration tests cover server authorization and tenant denial. Manual screen-reader certification and production-environment acceptance remain open.

## Executed checks

| Check | Result |
|---|---|
| `npm run build` | TypeScript compilation and Vite production bundling passed. |
| `npm run type-check` and `npm run lint` | Both exited successfully. |
| `npm run test -- --run` | 61 tests in 15 files passed. The pre-edit baseline had 58 tests in 14 files. |
| `python -m pytest services/api/tests/unit -q --tb=no` | 165 tests passed. |
| `python -m alembic upgrade head`, `python scripts/seed_demo.py`, then `python -m pytest tests/integration -q --tb=no` | A disposable PostgreSQL instance migrated to 0017. All 79 integration tests passed with disposable MinIO storage. Pytest reported 72 warnings. |
| Chromium route sweep | 53 live patterns and 30 demo routes at six widths, totaling 498 layout checks. Zero page overflows and uncaught JavaScript exceptions. The demo route sweep observed zero live API requests. |
| Chromium with the production bundle and seeded API | Signed in and out as an NGO administrator, reviewer, platform administrator and publication moderator. Visited all 44 private route patterns, checked anonymous redirection and wrong-role denial, dismissed a modal with Escape, created a project and found it using the project search. |

Some review, finding and detail routes used their unavailable-record state. The tests exercise selected form and decision paths. A human accessibility review and production acceptance remain outstanding.

## Files and visual evidence

Presentation changes are under `apps/web`. The route table above links to each live page source. Shared changes include the router and entry point, all five shell files, Tailwind configuration, global and enterprise styles, loading feedback, financial charts and the new PageHeader, ThemeToggle and WorkspaceTools components. The demo is implemented in `src/features/demo/{DemoWorkspace.tsx,DemoPublic.tsx,DemoRecords.tsx,model.ts}`. The three additional regression tests are in `src/test/workspace-redesign.test.tsx`.

The public screenshots show the directory's service-unavailable state. The mobile screenshot shows fictional session data. [Public desktop, light](evidence/frontend-redesign/public-desktop-light.png) · [Public desktop, dark](evidence/frontend-redesign/public-desktop-dark.png) · [Mobile demo](evidence/frontend-redesign/demo-mobile.png)
