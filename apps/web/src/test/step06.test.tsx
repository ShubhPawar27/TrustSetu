import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { PublicShell } from '@/app/shells/PublicShell'
import { AdminDashboard } from '@/pages/admin/AdminDashboard'
import { AiOperationsPage } from '@/pages/admin/AiOperationsPage'
import { NgoDashboard } from '@/pages/ngo/NgoDashboard'
import { ProjectDetailPage } from '@/pages/ngo/ProjectDetailPage'
import {
  adminApi,
  aiOpsApi,
  dataSourcesApi,
  integrationsApi,
  milestonesApi,
  organizationsApi,
  projectsApi,
  reconciliationApi,
  reportsApi,
} from '@/lib/api'

const ORG_ID = '11111111-1111-1111-1111-111111111111'
const PROJ_ID = '22222222-2222-2222-2222-222222222222'

vi.mock('@/features/auth/AuthContext', () => ({
  useAuth: () => ({
    user: {
      id: 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
      email: 'admin@trustsetu.local',
      display_name: 'Test Coordinator',
      status: 'active',
      platform_roles: ['PLATFORM_ADMIN'],
      organization_memberships: [
        {
          organization_id: ORG_ID,
          organization_name: 'Community Water Access Initiative',
          role: 'NGO_ADMIN',
          invitation_status: 'active',
        },
      ],
    },
    isLoading: false,
    login: vi.fn(),
    logout: vi.fn(),
  }),
}))

vi.mock('@/lib/api', async () => {
  const actual = await vi.importActual<typeof import('@/lib/api')>('@/lib/api')
  return {
    ...actual,
    adminApi: {
      listUsers: vi.fn(),
      provisionUser: vi.fn(),
      updateUserStatus: vi.fn(),
      assignPlatformRole: vi.fn(),
      revokePlatformRole: vi.fn(),
      listReviewerAssignments: vi.fn(),
      createReviewerAssignment: vi.fn(),
      revokeReviewerAssignment: vi.fn(),
      getSummary: vi.fn(),
      getMetrics: vi.fn(),
    },
    dataSourcesApi: {
      list: vi.fn(),
      searchOgdCatalog: vi.fn(),
    },
    organizationsApi: {
      list: vi.fn(),
      financialSummary: vi.fn(),
      listAuditEvents: vi.fn(),
      getComplianceReadiness: vi.fn(),
    },
    reconciliationApi: {
      getOrgSummary: vi.fn(),
    },
    integrationsApi: {
      listOrgNotifications: vi.fn(),
      markOrgNotificationRead: vi.fn(),
    },
    aiOpsApi: {
      getOverview: vi.fn(),
      verifyModel: vi.fn(),
      rollbackModel: vi.fn(),
    },
    projectsApi: {
      get: vi.fn(),
      update: vi.fn(),
    },
    milestonesApi: {
      list: vi.fn(),
      create: vi.fn(),
      update: vi.fn(),
    },
    reportsApi: {
      downloadCsv: vi.fn(),
      downloadJson: vi.fn(),
    },
  }
})

describe('Step 06 Full-Stack Website Integration Tests', () => {
  beforeEach(() => {
    cleanup()
    vi.clearAllMocks()
  })

  it('PublicShell footer exposes citizen navigation cleanly and excludes /demo link', () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={['/']}>
          <PublicShell />
        </MemoryRouter>
      </QueryClientProvider>
    )
    expect(screen.queryByRole('link', { name: /Simulated workspace/i })).toBeNull()
    expect(screen.getAllByRole('link', { name: /Explore NGOs/i }).length).toBeGreaterThanOrEqual(1)
  })

  it('AdminDashboard Platform Overview renders PostgreSQL summary, data sources, and governance audit', async () => {
    vi.mocked(adminApi.listUsers).mockResolvedValue({
      data: [],
      count: 0,
      request_id: 'r1',
    })
    vi.mocked(adminApi.getSummary).mockResolvedValue({
      data: {
        users: { total: 12, active: 11, disabled: 1 },
        organizations: { total: 343, real_world: 243, synthetic_demo: 100 },
        reviewer_assignments: { active: 4 },
        review_cases: { total: 8, open: 3, clarification_requested: 2, escalated: 0, closed: 3 },
        public_disclosures: { published: 1 },
        data_sources: { total: 12, active: 4, by_status: { active: 4 } },
        integration_providers: { total: 10, by_classification: {} },
        notifications: { total: 2, by_status: { captured_local: 2 } },
        recent_governance_events: [
          {
            id: 'ev-1',
            event_type: 'reviewer.assigned',
            entity_type: 'reviewer_assignment',
            request_id: 'req-1',
            created_at: '2026-12-28T10:00:00Z',
          },
        ],
      },
      request_id: 'r2',
    })
    vi.mocked(adminApi.getMetrics).mockResolvedValue({
      data: { requests_total: 42 },
      request_id: 'r3',
    })
    vi.mocked(dataSourcesApi.list).mockResolvedValue({
      data: [
        {
          id: 'ds-1',
          source_key: 'world_bank_india',
          display_name: 'World Bank India Projects',
          category: 'international_development',
          official_url: 'https://api.worldbank.org',
          status: 'active',
          license_name: 'CC BY 4.0',
          auth_requirement: 'none',
          data_origin: 'INTERNATIONAL_PUBLIC',
          supported_formats: ['json'],
          rate_limit_notes: null,
          notes: null,
          last_checked_at: null,
        },
      ],
      request_id: 'r4',
    })

    render(
      <MemoryRouter>
        <AdminDashboard />
      </MemoryRouter>
    )

    fireEvent.click(screen.getByRole('button', { name: 'Platform Overview' }))
    await waitFor(() => {
      expect(screen.getByText(/Real-World: 243/i)).toBeVisible()
    })
    expect(screen.getByText('World Bank India Projects')).toBeVisible()
    expect(screen.getByText('reviewer.assigned')).toBeVisible()
  })

  it('NgoDashboard displays Compliance Readiness and marks workflow notification read', async () => {
    vi.mocked(organizationsApi.financialSummary).mockResolvedValue({
      data: {
        currency: 'INR',
        total_projects: 1,
        active_projects: 1,
        total_grants: 1,
        active_grants: 1,
        total_awarded: '1200000.00',
        total_received: '1000000.00',
        total_allocated: '900000.00',
        undisbursed_award: '200000.00',
        unallocated_award: '300000.00',
        recognized_expenditure: '760000.00',
        remaining_award: '440000.00',
        remaining_received_funds: '240000.00',
        expenditure_status: 'posted',
        posted_expenditure_count: 5,
        grant_breakdown: [],
        project_breakdown: [],
        category_allocations: [],
      },
      request_id: 'r1',
    })
    vi.mocked(organizationsApi.listAuditEvents).mockResolvedValue({ data: [], request_id: 'r2' })
    vi.mocked(reconciliationApi.getOrgSummary).mockResolvedValue({ data: [], request_id: 'r3' })
    vi.mocked(organizationsApi.getComplianceReadiness).mockResolvedValue({
      data: {
        organization_id: ORG_ID,
        organization_name: 'Community Water Access Initiative',
        environment_scope: 'real_world',
        evaluated_at: '2026-12-28T10:00:00Z',
        summary_counts: { ready: 4, attention_required: 1, incomplete: 1, not_assessed: 0 },
        checks: [
          {
            key: 'registration_identity',
            label: 'Registration & Identity Metadata',
            category: 'organization',
            status: 'ready',
            count: 1,
            detail: 'Registration or DARPAN metadata is recorded.',
            action_path: `/dashboard/${ORG_ID}/profile`,
          },
        ],
        disclaimer: 'System evidence and data-readiness summary derived strictly from PostgreSQL records.',
      },
      request_id: 'r4',
    })
    vi.mocked(integrationsApi.listOrgNotifications).mockResolvedValue({
      data: [
        {
          id: 'notif-1',
          organization_id: ORG_ID,
          channel: 'email_local_capture',
          recipient_masked: 'or***@trustsetu360.local',
          subject: 'JANVISHWAS disclosure v1 published',
          event_type: 'disclosure_published',
          idempotency_key: 'k-1',
          payload_summary: 'Disclosure snapshot v1 approved for public display.',
          status: 'captured_local',
          attempts: 1,
          error_message: null,
          created_at: '2026-12-28T10:00:00Z',
          dispatched_at: '2026-12-28T10:00:00Z',
          read_at: null,
          acknowledged_by: null,
        },
      ],
      request_id: 'r5',
    })
    vi.mocked(integrationsApi.markOrgNotificationRead).mockResolvedValue({
      data: {
        id: 'notif-1',
        organization_id: ORG_ID,
        channel: 'email_local_capture',
        recipient_masked: 'or***@trustsetu360.local',
        subject: 'JANVISHWAS disclosure v1 published',
        event_type: 'disclosure_published',
        idempotency_key: 'k-1',
        payload_summary: 'Disclosure snapshot v1 approved for public display.',
        status: 'captured_local',
        attempts: 1,
        error_message: null,
        created_at: '2026-12-28T10:00:00Z',
        dispatched_at: '2026-12-28T10:00:00Z',
        read_at: '2026-12-28T10:05:00Z',
        acknowledged_by: 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
      },
      request_id: 'r6',
    })

    render(
      <MemoryRouter initialEntries={[`/dashboard/${ORG_ID}`]}>
        <Routes>
          <Route path="/dashboard/:organizationId" element={<NgoDashboard />} />
        </Routes>
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByText('Registration & Identity Metadata')).toBeVisible()
      expect(screen.getByText('JANVISHWAS disclosure v1 published')).toBeVisible()
    })

    fireEvent.click(screen.getByRole('button', { name: 'Mark Read' }))
    await waitFor(() => {
      expect(integrationsApi.markOrgNotificationRead).toHaveBeenCalledWith(ORG_ID, 'notif-1')
    })
  })

  it('AiOperationsPage displays provider_readiness and AnomalyLab offline evaluation metrics', async () => {
    vi.mocked(aiOpsApi.getOverview).mockResolvedValue({
      data: {
        environment: 'development',
        production_ai_verdict: 'NO-GO',
        safety_posture: {
          ai_provider: 'disabled',
          auto_retrain_enabled: false,
          auto_promote_enabled: false,
          proofextract_enabled: false,
          explainmyalert_enabled: true,
          explainmyalert_llm_enabled: false,
          askjanvishwas_enabled: true,
          askjanvishwas_llm_enabled: false,
        },
        provider_readiness: {
          explainmyalert: {
            provider: 'disabled',
            status: 'disabled',
            ready: false,
            privacy_classification: 'local_no_egress',
            missing_fields: [],
            reason: 'provider_disabled',
          },
          askjanvishwas: {
            provider: 'disabled',
            status: 'disabled',
            ready: false,
            privacy_classification: 'local_no_egress',
            missing_fields: [],
            reason: 'provider_disabled',
          },
        },
        anomalylab_evaluation: {
          experiment_id: 'exp_15_5_001',
          mode: 'offline_research_only',
          feature_count: 14,
          feature_schema_version: '15.5.0',
          test_metrics: { n_records: 1500, precision: 0.4483, recall: 0.4727, pr_auc: 0.3243, roc_auc: 0.8022 },
          time_forward_metrics: { n_records: 1860, precision: 0.4394, recall: 0.3021, pr_auc: 0.2932, roc_auc: 0.8254 },
        },
        pending_governance_decisions: [{ id: 'D-21', description: 'AnomalyLab pending', status: 'Pending' }],
        registry_persistence: 'postgresql',
        storage_healthy: true,
        capabilities: [],
        models: [],
        recent_lifecycle_events: [],
        telemetry: {
          prometheus_enabled: true,
          request_counts: {},
          fallback_counts: {},
          abstention_counts: {},
          validation_failure_counts: {},
          checksum_failure_counts: {},
          latency_summary_ms: {},
        },
      },
      request_id: 'r1',
    })

    render(
      <MemoryRouter>
        <AiOperationsPage />
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByText(/Optional LLM Provider Configuration Status/i)).toBeVisible()
      expect(screen.getByText(/AnomalyLab Evaluation \(exp_15_5_001/i)).toBeVisible()
    })
    expect(screen.getByText(/ROC-AUC: 0.8022/i)).toBeVisible()
  })

  it('ProjectDetailPage triggers Export JSON and Milestone Update modal', async () => {
    vi.mocked(projectsApi.get).mockResolvedValue({
      data: {
        id: PROJ_ID,
        organization_id: ORG_ID,
        name: 'Clean Borewell Phase 1',
        sector: 'Water',
        operational_area: 'Amravati',
        objectives: null,
        description: null,
        start_date: '2026-04-01',
        end_date: null,
        status: 'active',
        total_allocated: '500000.00',
        grant_count: 1,
        currency: 'INR',
        created_by: 'aaaaaaaa-aaaa-aaaa-aaaa-aaaaaaaaaaaa',
        created_at: '2026-04-01T00:00:00Z',
        updated_at: '2026-04-01T00:00:00Z',
        allocations: [],
      },
      request_id: 'r1',
    })
    vi.mocked(milestonesApi.list).mockResolvedValue({
      data: [
        {
          id: 'ms-1',
          organization_id: ORG_ID,
          project_id: PROJ_ID,
          title: 'Baseline Hydro Survey',
          description: 'Initial village mapping',
          planned_date: '2026-06-01',
          actual_date: null,
          status: 'in_progress',
          progress_percent: 40,
          progress_source_status: 'NGO_SUBMITTED',
          evidence_document_version_id: null,
          responsible_actor_id: null,
          created_at: '2026-04-01T00:00:00Z',
          updated_at: '2026-04-01T00:00:00Z',
        },
      ],
      request_id: 'r2',
    })
    vi.mocked(milestonesApi.update).mockResolvedValue({
      data: {
        id: 'ms-1',
        organization_id: ORG_ID,
        project_id: PROJ_ID,
        title: 'Baseline Hydro Survey',
        description: 'Completed report uploaded',
        planned_date: '2026-06-01',
        actual_date: '2026-05-30',
        status: 'completed',
        progress_percent: 100,
        progress_source_status: 'NGO_SUBMITTED',
        evidence_document_version_id: null,
        responsible_actor_id: null,
        created_at: '2026-04-01T00:00:00Z',
        updated_at: '2026-05-30T00:00:00Z',
      },
      request_id: 'r3',
    })

    render(
      <MemoryRouter initialEntries={[`/dashboard/${ORG_ID}/projects/${PROJ_ID}`]}>
        <Routes>
          <Route path="/dashboard/:organizationId/projects/:projectId" element={<ProjectDetailPage />} />
        </Routes>
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByText('Baseline Hydro Survey')).toBeVisible()
    })

    fireEvent.click(screen.getByRole('button', { name: 'Export JSON' }))
    expect(reportsApi.downloadJson).toHaveBeenCalledWith(
      `/organizations/${ORG_ID}/projects/${PROJ_ID}/export`,
      `project_${PROJ_ID}_report.json`
    )

    fireEvent.click(screen.getByRole('button', { name: 'Update' }))
    fireEvent.change(screen.getByLabelText(/Progress Percent/i), { target: { value: '100' } })
    fireEvent.click(screen.getByRole('button', { name: 'Save Progress' }))
    await waitFor(() => {
      expect(milestonesApi.update).toHaveBeenCalled()
    })
  })
})
