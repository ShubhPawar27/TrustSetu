import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { grantsApi, reconciliationApi } from '@/lib/api'
import { FindingDetailPage } from '@/pages/ngo/FindingDetailPage'
import { ReconciliationPage } from '@/pages/ngo/ReconciliationPage'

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

function baseGrantDetail() {
  return {
    data: {
      id: 'grant-1',
      organization_id: 'org-1',
      grant_name: 'Rural Drinking Water & Sanitation Grant 2026',
      funding_source: 'Jal Jeevan Support Consortium',
      sanction_reference: 'JJSC-MH-2026-019',
      reporting_period: 'FY2026-27',
      description: 'Clean water grant',
      award_amount: '1200000.00',
      currency: 'INR',
      start_date: '2026-04-01',
      end_date: '2027-03-31',
      status: 'active',
      created_by: 'user-fin-1',
      created_at: '2026-04-01T00:00:00Z',
      updated_at: '2026-04-01T00:00:00Z',
      financial_summary: {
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
        expenditure_status: 'posted_records_available' as const,
      },
    },
    request_id: 'req-g1',
  }
}

describe('Phase 10 GrantTrace Deterministic Reconciliation UI', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    mockRole = 'NGO_FINANCE'
  })

  it('renders ReconciliationPage with golden financials, stale badge, and findings list for NGO Finance', async () => {
    vi.spyOn(grantsApi, 'get').mockResolvedValue(baseGrantDetail() as any)
    vi.spyOn(reconciliationApi, 'listForGrant').mockResolvedValue({
      data: [
        {
          id: 'run-1',
          organization_id: 'org-1',
          grant_id: 'grant-1',
          ruleset_version: '1.0.0',
          input_fingerprint: 'a'.repeat(64),
          status: 'completed',
          initiated_by: 'user-fin-1',
          started_at: '2026-11-25T10:00:00Z',
          completed_at: '2026-11-25T10:00:01Z',
          finding_count: 1,
          findings_by_rule: { 'RULE-02': 1 },
          is_stale: true,
          reused: false,
        },
      ],
      meta: { page: 1, page_size: 10, total: 1, total_pages: 1 },
      current_input_fingerprint: 'b'.repeat(64),
      ruleset_version: '1.0.0',
      request_id: 'req-r1',
    })
    vi.spyOn(reconciliationApi, 'listReportedBalances').mockResolvedValue({
      data: [],
      meta: { page: 1, page_size: 20, total: 0, total_pages: 0 },
      request_id: 'req-rb',
    })
    vi.spyOn(reconciliationApi, 'listFindings').mockResolvedValue({
      data: [
        {
          id: 'find-1',
          rule_run_id: 'run-1',
          organization_id: 'org-1',
          grant_id: 'grant-1',
          finding_fingerprint: 'f'.repeat(64),
          rule_code: 'RULE-02',
          rule_version: '1.0.0',
          summary:
            "Recognized expenditure of INR 230000.00 in category 'Infrastructure' exceeds the current category allocation of INR 200000.00 by INR 30000.00.",
          observed_amount: '230000.00',
          expected_amount: '200000.00',
          difference_amount: '30000.00',
          calculation_details: { category: 'Infrastructure' },
          created_at: '2026-11-25T10:00:01Z',
          finding_records_count: 2,
        },
      ],
      meta: { page: 1, page_size: 20, total: 1, total_pages: 1 },
      request_id: 'req-f1',
    })

    render(
      <MemoryRouter initialEntries={['/dashboard/org-1/grants/grant-1/reconciliations']}>
        <Routes>
          <Route
            path="/dashboard/:organizationId/grants/:grantId/reconciliations"
            element={<ReconciliationPage />}
          />
        </Routes>
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByText('GrantTrace Reconciliation')).toBeInTheDocument()
    })

    expect(screen.getByText('Run GrantTrace Reconciliation')).toBeInTheDocument()
    expect(screen.getByText('Stale Evaluation')).toBeInTheDocument()
    expect(screen.getAllByText(/7,60,000\.00/).length).toBeGreaterThanOrEqual(1)
    await waitFor(() => {
      expect(screen.getByText(/exceeds the current category allocation/i)).toBeInTheDocument()
    })
  })

  it('hides mutation controls when accessed on reviewer route', async () => {
    mockRole = 'REVIEWER'
    vi.spyOn(grantsApi, 'get').mockResolvedValue(baseGrantDetail() as any)
    vi.spyOn(reconciliationApi, 'listForGrant').mockResolvedValue({
      data: [],
      meta: { page: 1, page_size: 10, total: 0, total_pages: 0 },
      request_id: 'req-r2',
    })
    vi.spyOn(reconciliationApi, 'listReportedBalances').mockResolvedValue({
      data: [],
      meta: { page: 1, page_size: 20, total: 0, total_pages: 0 },
      request_id: 'req-rb2',
    })

    render(
      <MemoryRouter initialEntries={['/review/organizations/org-1/grants/grant-1/reconciliations']}>
        <Routes>
          <Route
            path="/review/organizations/:organizationId/grants/:grantId/reconciliations"
            element={<ReconciliationPage />}
          />
        </Routes>
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByText('GrantTrace Reconciliation')).toBeInTheDocument()
    })

    expect(screen.queryByText('Run GrantTrace Reconciliation')).not.toBeInTheDocument()
    expect(screen.queryByText('+ Record Reported Balance (RULE-05)')).not.toBeInTheDocument()
  })

  it('renders FindingDetailPage with calculation breakdown, supporting links, and mandatory disclaimer', async () => {
    vi.spyOn(reconciliationApi, 'getFinding').mockResolvedValue({
      data: {
        id: 'find-1',
        rule_run_id: 'run-1',
        organization_id: 'org-1',
        grant_id: 'grant-1',
        finding_fingerprint: 'c'.repeat(64),
        rule_code: 'RULE-01',
        rule_version: '1.0.0',
        summary: "Multiple expenditure records (2) share invoice reference 'INV-2026-PIPE-01'.",
        observed_amount: null,
        expected_amount: null,
        difference_amount: null,
        calculation_details: {
          normalized_invoice_reference: 'INV-2026-PIPE-01',
          duplicate_count: 2,
        },
        created_at: '2026-11-25T10:00:01Z',
        finding_records_count: 1,
        finding_records: [
          {
            id: 'rec-1',
            record_role: 'subject',
            expenditure_id: 'exp-1',
            funding_receipt_id: null,
            budget_allocation_id: null,
            document_version_id: null,
            record_detail: {
              type: 'expenditure',
              transaction_reference: 'TXN-2026-001',
              invoice_reference: 'INV-2026-PIPE-01',
              expense_date: '2026-04-20',
              category: 'Infrastructure',
              amount: '240000.00',
              currency: 'INR',
              status: 'posted',
            },
          },
        ],
      },
      request_id: 'req-fd1',
    })

    render(
      <MemoryRouter initialEntries={['/dashboard/org-1/reconciliations/run-1/findings/find-1']}>
        <Routes>
          <Route
            path="/dashboard/:organizationId/reconciliations/:runId/findings/:findingId"
            element={<FindingDetailPage />}
          />
        </Routes>
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByText('Finding Breakdown')).toBeInTheDocument()
    })

    expect(
      screen.getByText('This finding is a review candidate and does not establish fraud or misconduct.')
    ).toBeInTheDocument()
    expect(screen.getByText('RULE-01')).toBeInTheDocument()
    expect(screen.getByText('TXN-2026-001')).toBeInTheDocument()
    expect(screen.getAllByText(/INV-2026-PIPE-01/).length).toBeGreaterThanOrEqual(1)
  })
})
