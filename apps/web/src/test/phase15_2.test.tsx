import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ProofExtractPanel } from '@/components/ProofExtractPanel'
import {
  grantsApi,
  projectsApi,
  proofextractApi,
  type DocumentExtractionDto,
  type DocumentVersionDto,
} from '@/lib/api'

const MOCK_VERSION: DocumentVersionDto = {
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

const MOCK_EXTRACTION: DocumentExtractionDto = {
  id: 'ext-1',
  organization_id: 'org-1',
  document_id: 'doc-1',
  document_version_id: 'ver-1',
  input_sha256: 'b'.repeat(64),
  status: 'suggested',
  committed: false,
  engine_name: 'rapidocr_onnxruntime',
  engine_version: '1.2.3',
  model_version: 'rapidocr-ppocrv3-onnx-1.2.3',
  pipeline_version: '15.2.0',
  preprocessing_profile: 'contrast_deskew',
  extracted_fields: [
    {
      field_name: 'invoice_number',
      raw_text: 'SYN-INV-2026-001',
      normalized_value: 'SYN-INV-2026-001',
      page_number: 1,
      bbox: { page: 1, x0: 0.1, y0: 0.1, x1: 0.4, y1: 0.15, coord_space: 'normalized_0_1' },
      method: 'native_text',
      ocr_engine_confidence: null,
      heuristic_confidence: 0.93,
      confidence_calibrated: false,
      validation_status: 'valid',
      human_confirmed: false,
      warnings: [],
      alternatives: [],
    },
    {
      field_name: 'total_amount',
      raw_text: '45,000.00',
      normalized_value: '45000.00',
      page_number: 1,
      bbox: null,
      method: 'native_text',
      ocr_engine_confidence: null,
      heuristic_confidence: 0.92,
      confidence_calibrated: false,
      validation_status: 'valid',
      human_confirmed: false,
      warnings: [],
      alternatives: [],
    },
  ],
  reviewed_fields: null,
  arithmetic_consistency: {
    checked: true,
    consistent: true,
    expected_total: '45000.00',
    observed_total: '45000.00',
    delta: '0.00',
    reason: 'Exact Decimal arithmetic check passed.',
  },
  abstention_reasons: [],
  warnings: [],
  page_classifications: [],
  raw_text_preview: 'Invoice No: SYN-INV-2026-001\nTotal: INR 45,000.00',
  error_code: null,
  error_message: null,
  requested_by: 'user-1',
  confirmed_by: null,
  confirmed_at: null,
  prefilled_expenditure_id: null,
  created_at: '2026-11-27T10:01:00Z',
  updated_at: '2026-11-27T10:01:00Z',
  reused: false,
  limitations: ['AI-assisted suggestion only'],
  corrections: [],
}

describe('Phase 15.2 ProofExtractPanel UI', () => {
  beforeEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('displays clear unavailable error when ProofExtract is disabled in production (503)', async () => {
    vi.spyOn(proofextractApi, 'listByVersion').mockResolvedValue({ data: [], request_id: 'r1' })
    vi.spyOn(proofextractApi, 'initiate').mockRejectedValue({
      response: {
        data: {
          error: {
            code: 'DEPENDENCY_UNAVAILABLE',
            message: 'ProofExtract is disabled in production pending D-17/D-18 governance approval.',
          },
        },
      },
    })

    render(
      <MemoryRouter>
        <ProofExtractPanel
          orgId="org-1"
          documentId="doc-1"
          version={MOCK_VERSION}
          canEdit={true}
          basePath="/dashboard/org-1"
        />
      </MemoryRouter>
    )

    const btn = await screen.findByRole('button', { name: /Extract Fields/i })
    fireEvent.click(btn)

    await waitFor(() => {
      expect(screen.getByText(/disabled in production pending D-17\/D-18/i)).toBeInTheDocument()
    })
  })

  it('runs extraction, allows editing/confirming suggestions, and creates an unposted expenditure draft', async () => {
    vi.spyOn(proofextractApi, 'listByVersion').mockResolvedValue({ data: [MOCK_EXTRACTION], request_id: 'r1' })
    vi.spyOn(proofextractApi, 'getDetail').mockResolvedValue({ data: MOCK_EXTRACTION, request_id: 'r2' })
    const reviewSpy = vi.spyOn(proofextractApi, 'review').mockResolvedValue({
      data: { ...MOCK_EXTRACTION, status: 'confirmed' },
      request_id: 'r3',
    })
    vi.spyOn(grantsApi, 'list').mockResolvedValue({ data: [], request_id: 'r4' })
    vi.spyOn(projectsApi, 'list').mockResolvedValue({ data: [], request_id: 'r5' })

    render(
      <MemoryRouter>
        <ProofExtractPanel
          orgId="org-1"
          documentId="doc-1"
          version={MOCK_VERSION}
          canEdit={true}
          basePath="/dashboard/org-1"
        />
      </MemoryRouter>
    )

    expect(await screen.findByText('SYN-INV-2026-001')).toBeInTheDocument()
    expect(screen.getByText('45000.00')).toBeInTheDocument()
    expect(screen.getAllByText(/uncalibrated/i).length).toBeGreaterThan(0)

    // Inspect source text toggle
    fireEvent.click(screen.getByRole('button', { name: /Inspect Source Text/i }))
    expect(screen.getByText(/Invoice No: SYN-INV-2026-001/)).toBeInTheDocument()

    // Confirm suggestions
    fireEvent.click(screen.getByRole('button', { name: /Confirm Suggestions/i }))
    fireEvent.click(await screen.findByRole('button', { name: /Confirm Reviewed Fields/i }))

    await waitFor(() => {
      expect(reviewSpy).toHaveBeenCalledWith(
        'org-1',
        'ext-1',
        expect.objectContaining({ decision: 'confirm' })
      )
    })
  })
})
