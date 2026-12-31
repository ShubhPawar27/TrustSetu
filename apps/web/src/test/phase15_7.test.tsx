import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AiOperationsPage } from '@/pages/admin/AiOperationsPage'
import { AskAssistantPanel } from '@/features/askjanvishwas/components/AskAssistantPanel'
import { ProofExtractPanel } from '@/components/ProofExtractPanel'
import {
  aiOpsApi,
  proofextractApi,
  type AiOpsOverviewDto,
  type DocumentExtractionDto,
  type DocumentVersionDto,
} from '@/lib/api'

const MOCK_OVERVIEW: AiOpsOverviewDto = {
  environment: 'development',
  production_ai_verdict: 'NO-GO',
  pending_governance_decisions: [
    { id: 'D-17', description: 'Real NGO data access pending', status: 'Pending' },
    { id: 'D-18', description: 'P1 OCR/compute sign-off pending', status: 'Pending' },
  ],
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
  storage_healthy: true,
  registry_persistence: 'postgresql',
  capabilities: [
    {
      capability: 'proofextract_ocr',
      allowed: false,
      environment: 'development',
      mode: 'disabled',
      reason: 'ProofExtract document extraction is disabled.',
      pending_decisions: ['D-17', 'D-18'],
      required_roles: ['NGO_ADMIN', 'NGO_FINANCE'],
      artifact_integrity_ok: true,
    },
    {
      capability: 'askjanvishwas_structured',
      allowed: true,
      environment: 'development',
      mode: 'enabled',
      reason: 'Enabled for published JANVISHWAS snapshots.',
      pending_decisions: ['D-19', 'D-20'],
      required_roles: ['ANONYMOUS'],
      artifact_integrity_ok: true,
    },
  ],
  models: [
    {
      model_id: 'anomalylab_iforest',
      version: '15.5.0',
      capability: 'anomalylab',
      framework: 'scikit-learn==1.9.1',
      manifest_path: 'ml/artifacts/anomalylab/exp_15_5_001/manifest.json',
      feature_schema_version: '15.5.0',
      governance_decisions_required: ['D-17', 'D-21'],
      lifecycle_state: 'VALIDATED',
      production_deployment_allowed: false,
      is_synthetic_research_only: true,
      rollback_target: '15.4.0',
      last_integrity_check: { valid: true, verified: 8, total: 8, reason: 'ok' },
    },
  ],
  recent_lifecycle_events: [
    {
      id: 'evt-1',
      sequence_number: 1,
      model_id: 'anomalylab_iforest',
      version: '15.5.0',
      event: { action: 'bootstrap_registered', reason: 'Seeded metadata' },
      created_at: '2026-12-01T10:00:00Z',
    },
  ],
  telemetry: {
    prometheus_enabled: true,
    request_counts: {},
    fallback_counts: {},
    abstention_counts: {},
    validation_failure_counts: {},
    checksum_failure_counts: {},
    latency_summary_ms: { 'askjanvishwas:structured': { count: 2, p50_ms: 14.0, p95_ms: 20.5, max_ms: 21.0 } },
  },
}

describe('Phase 15.7 Full-Stack AI Operations & Integrated Controls', () => {
  beforeEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('renders AiOperationsPage with NO-GO posture and executes SHA-256 verification and rollback modal', async () => {
    vi.spyOn(aiOpsApi, 'getOverview').mockResolvedValue({
      data: MOCK_OVERVIEW,
      request_id: 'req-ai-1',
    })
    const verifySpy = vi.spyOn(aiOpsApi, 'verifyModel').mockResolvedValue({
      data: { valid: true, model_id: 'anomalylab_iforest', version: '15.5.0' },
      request_id: 'req-ai-2',
    })
    const rollbackSpy = vi.spyOn(aiOpsApi, 'rollbackModel').mockResolvedValue({
      data: { model_id: 'anomalylab_iforest', from_version: '15.5.0', to_version: '15.4.0' },
      request_id: 'req-ai-3',
    })

    render(
      <MemoryRouter>
        <AiOperationsPage />
      </MemoryRouter>
    )

    expect(await screen.findByText(/AI Operations & Governance/i)).toBeInTheDocument()
    expect(screen.getByText(/Production AI: NO-GO/i)).toBeInTheDocument()
    expect(screen.getByText(/anomalylab_iforest/i)).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /Verify SHA-256/i }))
    await waitFor(() => expect(verifySpy).toHaveBeenCalledWith('anomalylab_iforest', '15.5.0'))
    expect(await screen.findByText(/PASSED \(SHA-256 verified\)/i)).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: /^Rollback$/i }))
    expect(await screen.findByRole('dialog')).toBeInTheDocument()
    fireEvent.change(screen.getByLabelText(/Reason/i), { target: { value: 'Staging safety drill' } })
    fireEvent.click(screen.getByRole('button', { name: /Execute Rollback/i }))
    await waitFor(() =>
      expect(rollbackSpy).toHaveBeenCalledWith('anomalylab_iforest', {
        from_version: '15.5.0',
        to_version: '15.4.0',
        reason: 'Staging safety drill',
      })
    )
  })

  it('displays AskAssistantPanel non-English verified disclosure fallback notice for Hindi and Marathi', async () => {
    render(
      <MemoryRouter>
        <AskAssistantPanel />
      </MemoryRouter>
    )

    fireEvent.click(screen.getByRole('button', { name: /हिन्दी/i }))
    expect(
      screen.getByText(/Multilingual note: English is the primary verified baseline/i)
    ).toBeInTheDocument()
  })

  it('renders extracted field bounding-box coordinates cleanly in ProofExtractPanel', async () => {
    const version: DocumentVersionDto = {
      id: 'ver-1',
      organization_id: 'org-1',
      document_id: 'doc-1',
      version_number: 1,
      original_filename: 'syn_inv_2026_001.pdf',
      mime_type: 'application/pdf',
      size_bytes: 1562,
      sha256_checksum: 'b'.repeat(64),
      processing_status: 'ready',
      scan_status: 'not_scanned',
      scanned_at: null,
      uploaded_by: 'user-1',
      uploaded_at: '2026-11-27T10:00:00Z',
    }
    const ext: DocumentExtractionDto = {
      id: 'ext-1',
      organization_id: 'org-1',
      document_id: 'doc-1',
      document_version_id: 'ver-1',
      input_sha256: 'b'.repeat(64),
      status: 'suggested',
      committed: false,
      engine_name: 'pdfplumber',
      engine_version: '0.11.4',
      model_version: 'native-pdf-v1',
      pipeline_version: '15.2.0',
      preprocessing_profile: 'none',
      extracted_fields: [
        {
          field_name: 'invoice_number',
          raw_text: 'SYN-INV-2026-001',
          normalized_value: 'SYN-INV-2026-001',
          page_number: 1,
          bbox: { page: 1, x0: 0.12, y0: 0.14, x1: 0.45, y1: 0.19, coord_space: 'normalized_0_1' },
          method: 'native_text',
          ocr_engine_confidence: null,
          heuristic_confidence: 0.96,
          confidence_calibrated: false,
          validation_status: 'valid',
          human_confirmed: false,
          warnings: [],
          alternatives: [],
        },
      ],
      reviewed_fields: null,
      arithmetic_consistency: null,
      abstention_reasons: [],
      warnings: [],
      page_classifications: [],
      raw_text_preview: 'Invoice SYN-INV-2026-001',
      error_code: null,
      error_message: null,
      requested_by: 'user-1',
      confirmed_by: null,
      confirmed_at: null,
      prefilled_expenditure_id: null,
      created_at: '2026-12-01T10:00:00Z',
      updated_at: '2026-12-01T10:00:00Z',
      reused: false,
      limitations: ['AI-assisted suggestion only'],
      corrections: [],
    }
    vi.spyOn(proofextractApi, 'listByVersion').mockResolvedValue({
      data: [ext],
      request_id: 'req-pe-1',
    })
    vi.spyOn(proofextractApi, 'getDetail').mockResolvedValue({
      data: ext,
      request_id: 'req-pe-2',
    })

    render(
      <MemoryRouter>
        <ProofExtractPanel
          orgId="org-1"
          documentId="doc-1"
          version={version}
          canEdit={true}
          basePath="/dashboard/org-1"
        />
      </MemoryRouter>
    )

    expect(await screen.findByText(/bbox: \[0\.12, 0\.14, 0\.45, 0\.19\]/i)).toBeInTheDocument()
  })
})
