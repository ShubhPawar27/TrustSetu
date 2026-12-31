import { fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { evidenceLinksApi, expendituresApi, grantsApi, organizationsApi, projectsApi } from '@/lib/api'
import { ExpenditureDetailPage } from '@/pages/ngo/ExpenditureDetailPage'
import { ExpendituresPage } from '@/pages/ngo/ExpendituresPage'
import { NgoDashboard } from '@/pages/ngo/NgoDashboard'

vi.mock('@/features/auth/AuthContext', () => ({
  useAuth: () => ({
    user: {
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
    },
    logout: vi.fn(),
  }),
}))

describe('Phase 8 Expenditure Ledger, Historical Corrections & Dashboard UI', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
  })

  it('ExpendituresPage renders recognized vs excluded tiles and hides write controls on reviewer route', async () => {
    vi.spyOn(grantsApi, 'list').mockResolvedValue({ data: [], request_id: 'r1' })
    vi.spyOn(projectsApi, 'list').mockResolvedValue({ data: [], request_id: 'r2' })
    vi.spyOn(expendituresApi, 'list').mockResolvedValue({
      data: [
        {
          id: 'exp-1',
          organization_id: 'org-1',
          grant_id: 'g-1',
          project_id: 'p-1',
          grant_name: 'Water Grant 2026',
          project_name: 'Village Handpumps',
          transaction_reference: 'TXN-2026-001',
          invoice_reference: 'INV-PIPE-01',
          expense_date: '2026-04-20',
          description: 'Pipes',
          category: 'Infrastructure',
          amount: '240000.00',
          currency: 'INR',
          status: 'posted',
          import_batch_id: null,
          source_row_number: null,
          supersedes_expenditure_id: null,
          replaced_by_expenditure_id: null,
          correction_reason: null,
          created_by: 'user-fin-1',
          created_at: '2026-04-20T10:00:00Z',
          updated_at: '2026-04-20T10:00:00Z',
          evidence_count: 1,
        },
      ],
      meta: { page: 1, page_size: 20, total: 1, total_pages: 1 },
      summary: {
        currency: 'INR',
        recognized_expenditure: '760000.00',
        posted_count: 5,
        draft_count: 2,
        superseded_count: 1,
        void_count: 0,
      },
      request_id: 'r3',
    })

    const { unmount } = render(
      <MemoryRouter initialEntries={['/dashboard/org-1/expenditures']}>
        <Routes>
          <Route path="/dashboard/:organizationId/expenditures" element={<ExpendituresPage />} />
        </Routes>
      </MemoryRouter>
    )

    await waitFor(() => expect(screen.getByText('TXN-2026-001')).toBeInTheDocument())
    expect(screen.getByText('₹7,60,000.00')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: /\+ Record & Post Expenditure/i })).toBeInTheDocument()
    unmount()

    render(
      <MemoryRouter initialEntries={['/review/organizations/org-1/expenditures']}>
        <Routes>
          <Route
            path="/review/organizations/:organizationId/expenditures"
            element={<ExpendituresPage />}
          />
        </Routes>
      </MemoryRouter>
    )
    await waitFor(() => expect(screen.getByText('TXN-2026-001')).toBeInTheDocument())
    expect(
      screen.queryByRole('button', { name: /\+ Record & Post Expenditure/i })
    ).not.toBeInTheDocument()
  })

  it('ExpenditureDetailPage blocks in-place edits on posted entry and supports correction confirmation flow', async () => {
    vi.spyOn(grantsApi, 'list').mockResolvedValue({ data: [], request_id: 'r1' })
    vi.spyOn(projectsApi, 'list').mockResolvedValue({ data: [], request_id: 'r2' })
    vi.spyOn(evidenceLinksApi, 'list').mockResolvedValue({ data: [], request_id: 'r2b' })
    vi.spyOn(expendituresApi, 'get').mockResolvedValue({
      data: {
        id: 'exp-50k',
        organization_id: 'org-1',
        grant_id: 'g-1',
        project_id: 'p-1',
        grant_name: 'Water Grant',
        project_name: 'Water Access',
        transaction_reference: 'TXN-GOLD-50K',
        invoice_reference: 'INV-50K',
        expense_date: '2026-05-10',
        description: 'Pump supply',
        category: 'Equipment',
        amount: '50000.00',
        currency: 'INR',
        status: 'posted',
        import_batch_id: null,
        source_row_number: null,
        supersedes_expenditure_id: null,
        replaced_by_expenditure_id: null,
        correction_reason: null,
        created_by: 'user-fin-1',
        created_at: '2026-05-10T10:00:00Z',
        updated_at: '2026-05-10T10:00:00Z',
        evidence_count: 1,
      },
      linked_evidence: [],
      correction_chain: [
        {
          id: 'exp-50k',
          organization_id: 'org-1',
          grant_id: 'g-1',
          project_id: 'p-1',
          transaction_reference: 'TXN-GOLD-50K',
          invoice_reference: 'INV-50K',
          expense_date: '2026-05-10',
          description: 'Pump supply',
          category: 'Equipment',
          amount: '50000.00',
          currency: 'INR',
          status: 'posted',
          import_batch_id: null,
          source_row_number: null,
          supersedes_expenditure_id: null,
          replaced_by_expenditure_id: null,
          correction_reason: null,
          created_by: 'user-fin-1',
          created_at: '2026-05-10T10:00:00Z',
          updated_at: '2026-05-10T10:00:00Z',
          evidence_count: 1,
        },
      ],
      grant_summary: {
        currency: 'INR',
        award_amount: '1200000.00',
        funds_received: '1000000.00',
        total_allocated: '1200000.00',
        undisbursed_award: '200000.00',
        unallocated_award: '0.00',
        recognized_expenditure: '760000.00',
        remaining_award: '440000.00',
        remaining_received_funds: '240000.00',
        award_utilization_pct: '63.33',
        received_utilization_pct: '76.00',
        receipt_count: 2,
        allocation_count: 4,
        posted_expenditure_count: 5,
        expenditure_status: 'posted_records_available',
      },
      request_id: 'r3',
    })

    render(
      <MemoryRouter initialEntries={['/dashboard/org-1/expenditures/exp-50k']}>
        <Routes>
          <Route
            path="/dashboard/:organizationId/expenditures/:expenditureId"
            element={<ExpenditureDetailPage />}
          />
        </Routes>
      </MemoryRouter>
    )

    await waitFor(() =>
      expect(screen.getAllByText('TXN-GOLD-50K').length).toBeGreaterThanOrEqual(1)
    )
    expect(screen.getByText(/cannot be edited in place/i)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Edit Draft' })).not.toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Create Historical Correction' }))
    expect(screen.getByText('Historical Expenditure Correction')).toBeInTheDocument()
    expect(screen.getByText(/Original Posted Entry \(Preserved\)/i)).toBeInTheDocument()
  })

  it('NgoDashboard renders golden recognized expenditure and remaining balances from database summary', async () => {
    vi.spyOn(organizationsApi, 'listAuditEvents').mockResolvedValue({ data: [], request_id: 'a1' })
    vi.spyOn(organizationsApi, 'financialSummary').mockResolvedValue({
      data: {
        currency: 'INR',
        total_projects: 1,
        active_projects: 1,
        total_grants: 1,
        active_grants: 1,
        total_awarded: '1200000.00',
        total_received: '1000000.00',
        total_allocated: '1200000.00',
        undisbursed_award: '200000.00',
        unallocated_award: '0.00',
        recognized_expenditure: '760000.00',
        remaining_award: '440000.00',
        remaining_received_funds: '240000.00',
        award_utilization_pct: '63.33',
        received_utilization_pct: '76.00',
        expenditure_status: 'posted_records_available',
        posted_expenditure_count: 5,
        grant_breakdown: [],
        project_breakdown: [],
        category_allocations: [],
      },
      request_id: 's1',
    })

    render(
      <MemoryRouter initialEntries={['/dashboard/org-1']}>
        <Routes>
          <Route path="/dashboard/:organizationId" element={<NgoDashboard />} />
        </Routes>
      </MemoryRouter>
    )

    await waitFor(() => expect(screen.getByText('₹7,60,000.00')).toBeInTheDocument())
    expect(screen.getByText('₹4,40,000.00')).toBeInTheDocument()
    expect(screen.getByText('₹2,40,000.00')).toBeInTheDocument()
    expect(screen.getByText(/63\.33% of awarded/)).toBeInTheDocument()
  })
})
