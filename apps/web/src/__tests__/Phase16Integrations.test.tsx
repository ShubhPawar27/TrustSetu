import { describe, expect, it, vi, beforeEach } from 'vitest'
import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { SourceBadge } from '@/components/SourceBadge'
import { SourceStatusLabel } from '@/features/janvishwas/components/SourceStatusLabel'
import { AdminIntegrationsPage } from '@/pages/admin/AdminIntegrationsPage'
import { ExternalIntegrationPanel } from '@/components/integrations/ExternalIntegrationPanel'
import { integrationsApi } from '@/lib/api'

vi.mock('@/lib/api', async () => {
  const actual = await vi.importActual<typeof import('@/lib/api')>('@/lib/api')
  return {
    ...actual,
    integrationsApi: {
      getAdminOverview: vi.fn(),
      updateAdminProvider: vi.fn(),
      checkAdminProviderHealth: vi.fn(),
      dispatchAdminNotification: vi.fn(),
      listOrgProviders: vi.fn(),
      listOrgReferences: vi.fn(),
      createOrgReference: vi.fn(),
      updateOrgConsent: vi.fn(),
      triggerOrgSync: vi.fn(),
      listOrgSyncRuns: vi.fn(),
      listOrgObservations: vi.fn(),
      reviewObservation: vi.fn(),
    },
  }
})

describe('Phase 16 External Integrations UI', () => {
  beforeEach(() => {
    vi.clearAllMocks()
  })

  it('renders API_RETRIEVED badges distinctly in both private and JANVISHWAS public UI', () => {
    render(
      <div>
        <SourceBadge status="API_RETRIEVED" />
        <SourceStatusLabel status="API_RETRIEVED" />
      </div>
    )
    const badges = screen.getAllByText('API retrieved')
    expect(badges).toHaveLength(2)
  })

  it('renders AdminIntegrationsPage with D-16 fail-closed governance posture and provider catalog', async () => {
    vi.mocked(integrationsApi.getAdminOverview).mockResolvedValue({
      data: {
        environment: 'development',
        governance_posture: {
          d16_real_integrations_status: 'Pending',
          external_integrations_enabled: false,
          synthetic_integrations_enabled: true,
          notification_email_mode: 'local_capture',
          notification_sms_enabled: false,
          production_government_integrations_go: false,
        },
        providers: [
          {
            id: '1111',
            provider_key: 'ngo_darpan',
            display_name: 'NGO DARPAN (NITI Aayog)',
            category: 'government_registry',
            official_portal_url: 'https://ngodarpan.gov.in',
            discovery_classification: 'NO_PUBLIC_API',
            integration_mode: 'manual_reference',
            auth_type: 'none',
            has_secret_ref: false,
            secret_ref_name: null,
            allowed_hosts: ['ngodarpan.gov.in'],
            base_url: 'https://ngodarpan.gov.in',
            is_enabled: false,
            allow_in_production: false,
            is_synthetic: false,
            timeout_ms: 5000,
            max_retries: 1,
            rate_limit_per_min: 30,
            terms_approved: false,
            privacy_approved: false,
            decision_ref: 'D-16',
            circuit_state: 'closed',
            consecutive_failures: 0,
            circuit_opened_at: null,
            last_health_status: null,
            last_health_checked_at: null,
            notes: 'No open API.',
          },
          {
            id: '2222',
            provider_key: 'synthetic_gov_sandbox',
            display_name: 'Synthetic Integration Contract Sandbox (NON-PRODUCTION)',
            category: 'synthetic_test',
            official_portal_url: 'http://127.0.0.1',
            discovery_classification: 'SYNTHETIC_CONTRACT_ONLY',
            integration_mode: 'synthetic_mock',
            auth_type: 'hmac_webhook',
            has_secret_ref: false,
            secret_ref_name: null,
            allowed_hosts: ['127.0.0.1'],
            base_url: null,
            is_enabled: true,
            allow_in_production: false,
            is_synthetic: true,
            timeout_ms: 5000,
            max_retries: 1,
            rate_limit_per_min: 30,
            terms_approved: false,
            privacy_approved: false,
            decision_ref: 'D-16',
            circuit_state: 'closed',
            consecutive_failures: 0,
            circuit_opened_at: null,
            last_health_status: 'healthy',
            last_health_checked_at: null,
            notes: 'Synthetic test only.',
          },
        ],
        recent_sync_runs: [],
        recent_webhook_events: [],
        recent_notifications: [
          {
            id: 'n1',
            organization_id: null,
            channel: 'email_local_capture',
            recipient_masked: 're***@audit.gov.in',
            subject: 'Disclosure Published',
            event_type: 'disclosure_published',
            idempotency_key: 'k1',
            payload_summary: 'Captured locally.',
            status: 'captured_local',
            attempts: 1,
            error_message: null,
            created_at: new Date().toISOString(),
            dispatched_at: new Date().toISOString(),
          },
        ],
        telemetry: {},
      },
      request_id: 'req-1',
    })

    render(
      <MemoryRouter>
        <AdminIntegrationsPage />
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByText(/Live Government Integrations: FAIL-CLOSED PENDING DECISION D-16/i)).toBeInTheDocument()
    })
    expect(screen.getByText('NGO DARPAN (NITI Aayog)')).toBeInTheDocument()
    expect(screen.getByText('NO_PUBLIC_API')).toBeInTheDocument()
    expect(screen.getByText('SYNTHETIC ONLY')).toBeInTheDocument()
    expect(screen.getByText('Disclosure Published')).toBeInTheDocument()
  })

  it('renders ExternalIntegrationPanel financial comparison with explicit SYNTHETIC badge and variance', async () => {
    vi.mocked(integrationsApi.listOrgProviders).mockResolvedValue({ data: [], request_id: 'r1' })
    vi.mocked(integrationsApi.listOrgReferences).mockResolvedValue({
      data: [
        {
          id: 'ref-1',
          organization_id: 'org-1',
          provider_key: 'ngo_darpan',
          external_identifier: 'MH/2023/0123456',
          external_entity_name: 'Community Water Access Initiative',
          registration_type: 'ngo_darpan',
          consent_status: 'not_required',
          consent_granted_at: null,
          authorization_status: 'authorized',
          match_confidence_status: 'exact_id_match',
          linked_source_record_id: null,
          last_synced_at: null,
          format_advisory: null,
          notes: null,
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
        },
      ],
      request_id: 'r2',
    })
    vi.mocked(integrationsApi.listOrgObservations).mockResolvedValue({
      data: [
        {
          id: 'obs-1',
          organization_id: 'org-1',
          provider_key: 'synthetic_gov_sandbox',
          sync_run_id: 'sync-1',
          source_record_id: 'src-1',
          grant_id: null,
          document_version_id: null,
          external_record_id: 'syn-obs-01',
          record_kind: 'disbursement_observation',
          source_status: 'API_RETRIEVED',
          is_synthetic: true,
          observed_amount_inr: '1150000.00',
          internal_amount_inr: '1000000.00',
          variance_amount_inr: '150000.00',
          reconciliation_status: 'amount_mismatch',
          external_entity_name: null,
          external_period_start: null,
          external_period_end: null,
          external_observed_at: new Date().toISOString(),
          payload_sha256: 'a'.repeat(64),
          safe_summary: {
            discrepancy_note: 'Variance requires human verification.',
          },
          human_review_status: 'pending_review',
          reviewed_at: null,
          review_notes: null,
          superseded_by_id: null,
          created_at: new Date().toISOString(),
        },
      ],
      request_id: 'r3',
    })

    render(<ExternalIntegrationPanel orgId="org-1" canRegisterRef={true} canTriggerSync={true} />)

    await waitFor(() => {
      expect(screen.getByText(/ngo_darpan · MH\/2023\/0123456/i)).toBeInTheDocument()
    })
    expect(screen.getByText('SYNTHETIC DATA')).toBeInTheDocument()
    expect(screen.getByText('amount_mismatch')).toBeInTheDocument()
    expect(screen.getByText('Variance requires human verification.')).toBeInTheDocument()
  })
})
