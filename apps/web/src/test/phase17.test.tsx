import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ingestionApi, publicApi } from '@/lib/api'
import { ReviewerShell } from '@/app/shells/ReviewerShell'
import { UniversalIngestionPanel } from '@/components/UniversalIngestionPanel'
import { NgoDirectoryPage } from '@/features/janvishwas/pages/NgoDirectoryPage'

let mockRole: 'REVIEWER' | 'NGO_ADMIN' = 'REVIEWER'

vi.mock('@/features/auth/AuthContext', () => ({
  useAuth: () =>
    mockRole === 'REVIEWER'
      ? {
          user: {
            id: 'rev-1',
            email: 'reviewer@audit.gov.in',
            display_name: 'Dr. Anand Reviewer',
            platform_roles: [],
            organization_memberships: [],
            reviewer_assignments: [
              {
                organization_id: '11111111-1111-1111-1111-111111111111',
                organization_name: 'Community Water Access Initiative',
                scope_type: 'organization',
                grant_id: null,
                grant_name: null,
                project_id: null,
                project_name: null,
              },
            ],
          },
          logout: vi.fn(),
        }
      : {
          user: {
            id: 'ngo-1',
            email: 'admin@communitywater.org',
            display_name: 'NGO Admin',
            platform_roles: [],
            organization_memberships: [
              {
                organization_id: '11111111-1111-1111-1111-111111111111',
                organization_name: 'Community Water Access Initiative',
                role: 'NGO_ADMIN',
              },
            ],
            reviewer_assignments: [],
          },
          logout: vi.fn(),
        },
}))

describe('Phase 17 Real-World UI, Org Resolution & Universal Ingestion', () => {
  beforeEach(() => {
    cleanup()
    vi.restoreAllMocks()
    mockRole = 'REVIEWER'
  })

  it('ReviewerShell renders resolved organization name instead of truncated UUID placeholder', async () => {
    render(
      <MemoryRouter initialEntries={['/review/organizations/11111111-1111-1111-1111-111111111111/grants']}>
        <Routes>
          <Route path="/review/organizations/:organizationId/*" element={<ReviewerShell />}>
            <Route path="grants" element={<div>Grants Child Route</div>} />
          </Route>
        </Routes>
      </MemoryRouter>
    )

    expect(screen.getAllByText(/Community Water Access Initiative/i).length).toBeGreaterThan(0)
    expect(screen.queryByText(/Org Grants \(organization:/i)).toBeNull()
  })

  it('UniversalIngestionPanel renders multi-format options and triggers dry-run preview & commit', async () => {
    vi.spyOn(ingestionApi, 'listOrgBatches').mockResolvedValue({
      data: [],
      request_id: 'req-1',
    })
    vi.spyOn(ingestionApi, 'submitManual').mockResolvedValue({
      data: {
        id: null,
        organization_id: '11111111-1111-1111-1111-111111111111',
        source_key: 'ngo_darpan',
        ingest_format: 'manual',
        target_entity: 'expenditure',
        environment_scope: 'real_world',
        data_origin: 'NGO_SUBMITTED',
        status: 'preview',
        total_records: 1,
        valid_records: 1,
        duplicate_records: 0,
        failed_records: 0,
        committed_records: 0,
        failed_report: [],
        preview_rows: [{ transaction_reference: 'MAN-TXN-2026-01', amount: '15000.00' }],
        original_filename: null,
        source_url: null,
        file_sha256: null,
        created_at: new Date().toISOString(),
        committed_at: null,
        rolled_back_at: null,
      },
      request_id: 'req-2',
    })

    render(<UniversalIngestionPanel orgId="11111111-1111-1111-1111-111111111111" canWrite={true} />)
    expect(screen.getByText(/Multi-Format Data Ingestion Center/i)).toBeTruthy()

    fireEvent.click(screen.getByRole('button', { name: /Manual Structured Entry/i }))
    const input = screen.getByLabelText('Manual Records JSON Array')
    expect(input).toHaveValue('')
    fireEvent.change(input, { target: { value: JSON.stringify([{ transaction_reference: 'TEST', amount: '15000.00' }]) } })
    fireEvent.click(screen.getByRole('button', { name: /Dry-Run Preview/i }))

    await waitFor(() => {
      expect(screen.getByText(/Dry-run preview ready: 1 valid/i)).toBeTruthy()
    })
  })

  it('NgoDirectoryPage exposes Financial Year and Funding Type filters cleanly', async () => {
    vi.spyOn(publicApi, 'getFacets').mockResolvedValue({
      data: {
        published_ngos_count: 1,
        states: ['Maharashtra'],
        sectors: ['Water & Sanitation'],
        districts_by_state: { Maharashtra: ['Amravati'] },
        financial_years: ['FY 2025-26', 'FY 2026-27'],
        funding_types: ['indian_gov_grant', 'csr'],
      },
      request_id: 'req-f',
    })
    vi.spyOn(publicApi, 'searchNgos').mockResolvedValue({
      data: [],
      meta: { page: 1, page_size: 20, total: 0, total_pages: 0 },
      request_id: 'req-s',
    })

    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={['/ngos']}>
          <NgoDirectoryPage />
        </MemoryRouter>
      </QueryClientProvider>
    )

    await waitFor(() => {
      expect(screen.getByLabelText(/Financial Year/i)).toBeTruthy()
      expect(screen.getByLabelText(/Funding Type/i)).toBeTruthy()
    })
  })
})
