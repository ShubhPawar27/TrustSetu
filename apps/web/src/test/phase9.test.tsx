import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { expendituresApi, importsApi, organizationsApi } from '@/lib/api'
import { ExpenditureDetailPage } from '@/pages/ngo/ExpenditureDetailPage'
import { ImportsPage } from '@/pages/ngo/ImportsPage'

let mockRole: 'NGO_FINANCE' | 'REVIEWER' = 'NGO_FINANCE'

vi.mock('@/features/auth/AuthContext', () => ({
  useAuth: () => ({
    user:
      mockRole === 'NGO_FINANCE'
        ? {
            id: 'user-fin-1',
            email: 'finance@communitywater.org',
            display_name: 'Demo NGO Finance',
            platform_roles: [],
            organization_memberships: [
              {
                organization_id: 'org-1',
                organization_name: 'Community Water Access Initiative',
                role: 'NGO_FINANCE',
              },
            ],
            reviewer_assignments: [],
          }
        : {
            id: 'user-rev-1',
            email: 'reviewer@audit.gov.in',
            display_name: 'Demo Reviewer',
            platform_roles: [],
            organization_memberships: [],
            reviewer_assignments: [
              {
                id: 'ra-1',
                organization_id: 'org-1',
                scope_type: 'organization',
                grant_id: null,
                project_id: null,
              },
            ],
          },
    logout: vi.fn(),
  }),
}))

function baseContract() {
  return {
    data: {
      template_columns: [
        'grant_id',
        'project_id',
        'transaction_reference',
        'invoice_reference',
        'expense_date',
        'description',
        'category',
        'amount',
        'currency',
      ],
      required_columns: [
        'grant_id',
        'project_id',
        'transaction_reference',
        'expense_date',
        'description',
        'category',
        'amount',
        'currency',
      ],
      optional_columns: ['invoice_reference'],
      column_aliases: {},
      date_format: 'YYYY-MM-DD (ISO-8601)',
      currency: 'INR',
      amount_format: 'Positive decimal INR',
      limits: {
        max_file_size_bytes: 5242880,
        max_rows: 2000,
        max_field_length: 2000,
        max_validation_errors_stored: 500,
      },
      imported_status_policy: 'posted',
      row_numbering_rule: 'Header row 1; data starts at 2',
      available_grants: [{ id: 'g-1', grant_name: 'Water Grant', sanction_reference: 'SAN-1' }],
      available_projects: [{ id: 'p-1', name: 'Handpumps' }],
    },
    request_id: 'r-c',
  }
}

function baseOrgSummary(recognized = '760000.00') {
  return {
    data: {
      currency: 'INR',
      total_projects: 1,
      active_projects: 1,
      total_grants: 1,
      active_grants: 1,
      total_awarded: '1200000.00',
      total_received: '1000000.00',
      total_allocated: '1000000.00',
      undisbursed_award: '200000.00',
      unallocated_award: '200000.00',
      recognized_expenditure: recognized,
      remaining_award: recognized === '810000.00' ? '390000.00' : '440000.00',
      remaining_received_funds: recognized === '810000.00' ? '190000.00' : '240000.00',
      award_utilization_pct: '67.50',
      received_utilization_pct: '81.00',
      expenditure_status: 'posted_records_available',
      posted_expenditure_count: 5,
      grant_breakdown: [],
      project_breakdown: [],
      category_allocations: [],
    },
    request_id: 'r-s',
  }
}

describe('Phase 9 CSV Import 5-Step UI & Expenditure Source Provenance', () => {
  beforeEach(() => {
    mockRole = 'NGO_FINANCE'
    vi.restoreAllMocks()
  })

  it('ImportsPage runs full 5-step upload -> preview -> validate -> confirm -> commit flow', async () => {
    vi.spyOn(importsApi, 'getContract').mockResolvedValue(baseContract())
    const summarySpy = vi
      .spyOn(organizationsApi, 'financialSummary')
      .mockResolvedValueOnce(baseOrgSummary('760000.00'))
      .mockResolvedValueOnce(baseOrgSummary('810000.00'))
    vi.spyOn(importsApi, 'list').mockResolvedValue({
      data: [],
      meta: { page: 1, page_size: 10, total: 0, total_pages: 0 },
      request_id: 'r-l',
    })

    const uploadedBatch = {
      id: 'batch-1',
      organization_id: 'org-1',
      uploaded_by: 'user-fin-1',
      uploaded_by_name: 'Demo NGO Finance',
      original_filename: 'golden_50k.csv',
      file_sha256: 'a'.repeat(64),
      idempotency_key: 'csv-1',
      status: 'uploaded' as const,
      total_rows: null,
      valid_rows: null,
      invalid_rows: null,
      mapped_columns: [],
      total_error_count: 0,
      errors_truncated: false,
      validation_errors: [],
      committed_expenditure_count: 0,
      created_at: '2026-11-25T10:00:00Z',
      committed_at: null,
    }

    vi.spyOn(importsApi, 'upload').mockResolvedValue({
      data: uploadedBatch,
      idempotent_replay: false,
      request_id: 'r-up',
    })
    vi.spyOn(importsApi, 'get').mockResolvedValue({
      data: uploadedBatch,
      preview: {
        is_validated: false,
        raw_headers: ['grant_id', 'project_id', 'transaction_reference', 'expense_date', 'description', 'category', 'amount', 'currency'],
        column_mapping: {},
        mapped_columns: ['grant_id', 'project_id', 'transaction_reference', 'expense_date', 'description', 'category', 'amount', 'currency'],
        structural_errors: [],
        total_detected_rows: 3,
        rows: [
          {
            source_row_number: 2,
            grant_id: 'g-1',
            project_id: 'p-1',
            transaction_reference: 'TXN-CSV-01',
            invoice_reference: 'INV-CSV-01',
            expense_date: '2026-08-01',
            description: 'Row 1 pipes',
            category: 'Infrastructure',
            amount: '10000.00',
            currency: 'INR',
          },
        ],
        meta: { page: 1, page_size: 20, total: 3, total_pages: 1 },
      },
      request_id: 'r-g',
    })
    vi.spyOn(importsApi, 'validate').mockResolvedValue({
      data: {
        ...uploadedBatch,
        status: 'validated',
        total_rows: 3,
        valid_rows: 3,
        invalid_rows: 0,
      },
      validation_summary: {
        currency: 'INR',
        total_rows: 3,
        valid_rows: 3,
        invalid_rows: 0,
        total_valid_amount: '50000.00',
        total_error_count: 0,
        errors_truncated: false,
        can_commit: true,
        imported_status_policy: 'posted',
      },
      request_id: 'r-v',
    })
    vi.spyOn(importsApi, 'commit').mockResolvedValue({
      data: {
        ...uploadedBatch,
        status: 'committed',
        total_rows: 3,
        valid_rows: 3,
        invalid_rows: 0,
        committed_expenditure_count: 3,
        committed_at: '2026-11-25T10:05:00Z',
      },
      committed_count: 3,
      committed_total_amount: '50000.00',
      idempotent_replay: false,
      request_id: 'r-cm',
    })

    const { container } = render(
      <MemoryRouter initialEntries={['/dashboard/org-1/imports']}>
        <Routes>
          <Route path="/dashboard/:organizationId/imports" element={<ImportsPage />} />
        </Routes>
      </MemoryRouter>
    )

    await waitFor(() => expect(screen.getByText(/Step 1 — Upload CSV File/i)).toBeInTheDocument())
    const fileInput = container.querySelector('input[type="file"]') as HTMLInputElement
    const file = new File(['grant_id,project_id\ng1,p1\n'], 'golden_50k.csv', { type: 'text/csv' })
    fireEvent.change(fileInput, { target: { files: [file] } })

    fireEvent.click(screen.getByRole('button', { name: /Upload & Preview CSV/i }))
    await waitFor(() => expect(screen.getByText(/TXN-CSV-01/i)).toBeInTheDocument())

    fireEvent.click(screen.getByRole('button', { name: /Run Strict Row Validation/i }))
    await waitFor(() =>
      expect(screen.getByText(/All rows passed validation with zero errors/i)).toBeInTheDocument()
    )

    fireEvent.click(screen.getByRole('button', { name: /Continue to Review & Commit/i }))
    await waitFor(() =>
      expect(screen.getByText(/Step 4 — Review Summary & Confirm Atomic Commit/i)).toBeInTheDocument()
    )
    expect(screen.getAllByText(/₹50,000\.00/).length).toBeGreaterThanOrEqual(1)

    const confirmBox = screen.getByRole('checkbox')
    fireEvent.click(confirmBox)
    fireEvent.click(screen.getByRole('button', { name: /Confirm & Commit Batch/i }))

    await waitFor(() => expect(screen.getByText(/Step 5 — Import Committed/i)).toBeInTheDocument())
    expect(summarySpy).toHaveBeenCalledTimes(2)
    expect(screen.getByText('₹8,10,000.00')).toBeInTheDocument()
  })

  it('ImportsPage blocks commit when validation reports row errors and hides write UI for reviewer', async () => {
    vi.spyOn(importsApi, 'getContract').mockResolvedValue(baseContract())
    vi.spyOn(organizationsApi, 'financialSummary').mockResolvedValue(baseOrgSummary())
    const failedBatch = {
      id: 'batch-fail',
      organization_id: 'org-1',
      uploaded_by: 'user-fin-1',
      uploaded_by_name: 'Demo NGO Finance',
      original_filename: 'bad_rows.csv',
      file_sha256: 'b'.repeat(64),
      idempotency_key: 'csv-2',
      status: 'failed' as const,
      total_rows: 2,
      valid_rows: 1,
      invalid_rows: 1,
      mapped_columns: ['grant_id'],
      total_error_count: 1,
      errors_truncated: false,
      validation_errors: [
        {
          row_number: 4,
          field: 'amount',
          code: 'INVALID_AMOUNT',
          message: 'Amount must be a valid decimal greater than zero.',
        },
      ],
      committed_expenditure_count: 0,
      created_at: '2026-11-25T10:00:00Z',
      committed_at: null,
    }
    vi.spyOn(importsApi, 'list').mockResolvedValue({
      data: [failedBatch],
      meta: { page: 1, page_size: 10, total: 1, total_pages: 1 },
      request_id: 'r-l',
    })
    vi.spyOn(importsApi, 'get').mockResolvedValue({
      data: failedBatch,
      preview: null,
      request_id: 'r-g',
    })

    const { unmount } = render(
      <MemoryRouter initialEntries={['/dashboard/org-1/imports?batch=batch-fail']}>
        <Routes>
          <Route path="/dashboard/:organizationId/imports" element={<ImportsPage />} />
        </Routes>
      </MemoryRouter>
    )

    await waitFor(() => expect(screen.getByText(/INVALID_AMOUNT/)).toBeInTheDocument())
    const continueBtn = screen.getByRole('button', { name: /Continue to Review & Commit/i })
    expect(continueBtn).toBeDisabled()
    unmount()

    mockRole = 'REVIEWER'
    render(
      <MemoryRouter initialEntries={['/review/organizations/org-1/imports?batch=batch-fail']}>
        <Routes>
          <Route path="/review/organizations/:organizationId/imports" element={<ImportsPage />} />
        </Routes>
      </MemoryRouter>
    )
    await waitFor(() => expect(screen.getByText(/INVALID_AMOUNT/)).toBeInTheDocument())
    expect(screen.queryByRole('button', { name: /Confirm & Commit Batch/i })).not.toBeInTheDocument()
  })

  it('ExpenditureDetailPage displays preserved CSV source provenance across corrections', async () => {
    vi.spyOn(expendituresApi, 'get').mockResolvedValue({
      data: {
        id: 'exp-rep-1',
        organization_id: 'org-1',
        grant_id: 'g-1',
        project_id: 'p-1',
        grant_name: 'Water Grant',
        project_name: 'Handpumps',
        transaction_reference: 'TXN-CSV-02',
        invoice_reference: 'INV-CSV-02',
        expense_date: '2026-08-02',
        description: 'Corrected imported expense',
        category: 'Infrastructure',
        amount: '14500.00',
        currency: 'INR',
        status: 'posted',
        import_batch_id: null,
        source_row_number: null,
        origin_import_batch_id: 'batch-1',
        origin_source_row_number: 3,
        origin_import_filename: 'golden_50k.csv',
        origin_import_committed_at: '2026-11-25T10:05:00Z',
        supersedes_expenditure_id: 'exp-orig-1',
        replaced_by_expenditure_id: null,
        correction_reason: 'Adjusted discount',
        created_by: 'user-fin-1',
        created_at: '2026-11-25T10:10:00Z',
        updated_at: '2026-11-25T10:10:00Z',
        evidence_count: 0,
      },
      linked_evidence: [],
      correction_chain: [],
      grant_summary: null,
      request_id: 'r-d',
    })

    render(
      <MemoryRouter initialEntries={['/dashboard/org-1/expenditures/exp-rep-1']}>
        <Routes>
          <Route
            path="/dashboard/:organizationId/expenditures/:expenditureId"
            element={<ExpenditureDetailPage />}
          />
        </Routes>
      </MemoryRouter>
    )

    await waitFor(() => expect(screen.getByText(/CSV Source Provenance/i)).toBeInTheDocument())
    expect(screen.getByText('batch-1')).toBeInTheDocument()
    expect(screen.getByText(/golden_50k\.csv/)).toBeInTheDocument()
    expect(screen.getByText(/#3/)).toBeInTheDocument()
  })
})
