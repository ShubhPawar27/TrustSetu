import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import {
  adminApi,
  adminReviewCasesApi,
  documentsApi,
  ngoClarificationsApi,
  organizationsApi,
  reconciliationApi,
  reviewCasesApi,
  type ReviewCaseDetailDto,
  type ReviewCaseListItemDto,
} from '@/lib/api'
import { ReviewerDashboard } from '@/pages/reviewer/ReviewerDashboard'
import { CaseQueue } from '@/pages/reviewer/CaseQueue'
import { CaseDetailPage } from '@/pages/reviewer/CaseDetailPage'
import { ClarificationsPage } from '@/pages/ngo/ClarificationsPage'
import { ClarificationDetailPage } from '@/pages/ngo/ClarificationDetailPage'
import { FindingDetailPage } from '@/pages/ngo/FindingDetailPage'
import { AdminDashboard } from '@/pages/admin/AdminDashboard'

let mockRole: 'REVIEWER' | 'NGO_FINANCE' | 'PLATFORM_ADMIN' = 'REVIEWER'

vi.mock('@/features/auth/AuthContext', () => ({
  useAuth: () => {
    if (mockRole === 'NGO_FINANCE') {
      return {
        user: {
          id: 'user-ngo-1',
          email: 'finance@communitywater.org',
          display_name: 'Priya Sharma (NGO Finance)',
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
      }
    }
    if (mockRole === 'PLATFORM_ADMIN') {
      return {
        user: {
          id: 'user-admin-1',
          email: 'admin@trustsetu.org',
          display_name: 'System Admin',
          platform_roles: ['PLATFORM_ADMIN'],
          organization_memberships: [],
          reviewer_assignments: [],
        },
        logout: vi.fn(),
      }
    }
    return {
      user: {
        id: 'user-rev-1',
        email: 'reviewer@audit.gov.in',
        display_name: 'Dr. Anand Reviewer',
        platform_roles: [],
        organization_memberships: [],
        reviewer_assignments: [
          {
            organization_id: 'org-1',
            scope_type: 'grant',
            grant_id: 'grant-1',
            project_id: null,
          },
        ],
      },
      logout: vi.fn(),
    }
  },
}))

function sampleCaseItem(overrides: Partial<ReviewCaseListItemDto> = {}): ReviewCaseListItemDto {
  return {
    id: 'case-1',
    organization_id: 'org-1',
    organization_name: 'Community Water Access Initiative',
    finding_id: 'finding-1',
    rule_run_id: 'run-1',
    grant_id: 'grant-1',
    grant_name: 'Rural Drinking Water & Sanitation Grant 2026',
    project_ids: ['proj-1'],
    rule_code: 'RULE-01',
    rule_version: '1.0',
    ruleset_version: '1.0.0',
    finding_summary: 'Duplicate normalized invoice reference INV-2026-088 across posted rows.',
    observed_amount: '150000.00',
    expected_amount: '75000.00',
    difference_amount: '75000.00',
    assigned_reviewer_user_id: 'user-rev-1',
    assigned_reviewer_name: 'Dr. Anand Reviewer',
    status: 'under_review',
    version: 2,
    clarification_rounds: 0,
    latest_clarification_message: null,
    latest_clarification_at: null,
    created_at: '2026-11-26T08:00:00Z',
    updated_at: '2026-11-26T09:00:00Z',
    closed_at: null,
    ...overrides,
  }
}

function sampleCaseDetail(overrides: Partial<ReviewCaseDetailDto> = {}): ReviewCaseDetailDto {
  return {
    ...sampleCaseItem(),
    reconciliation_started_at: '2026-11-26T07:50:00Z',
    reconciliation_completed_at: '2026-11-26T07:51:00Z',
    input_fingerprint: 'a'.repeat(64),
    finding_fingerprint: 'b'.repeat(64),
    calculation_details: {
      normalized_invoice: 'INV2026088',
      duplicate_count: 2,
    },
    supporting_records: [
      {
        id: 'sr-1',
        record_role: 'subject',
        expenditure_id: 'exp-1',
        funding_receipt_id: null,
        budget_allocation_id: null,
        document_version_id: null,
        detail: {
          entity_type: 'expenditure',
          transaction_reference: 'TXN-2026-101',
          invoice_reference: 'INV-2026-088',
          expense_date: '2026-08-12',
          category: 'Equipment',
          amount: '75000.00',
          current_status: 'posted',
          project_id: 'proj-1',
          project_name: 'Village Handpump Program',
          superseded_by: [],
          csv_import_provenance: {
            import_batch_id: 'batch-1',
            original_filename: 'q2_expenditures.csv',
            source_row_number: 4,
            file_sha256: 'c'.repeat(64),
          },
        },
      },
    ],
    case_evidence_links: [
      {
        id: 'evl-1',
        organization_id: 'org-1',
        target_type: 'expenditure',
        target_id: 'exp-1',
        document_version_id: 'dv-1',
        document_id: 'doc-1',
        document_title: 'Pump Vendor Invoice',
        document_type: 'invoice',
        version_number: 1,
        original_filename: 'inv_088.pdf',
        mime_type: 'application/pdf',
        size_bytes: 24500,
        sha256_checksum: 'd'.repeat(64),
        processing_status: 'ready',
        scan_status: 'not_scanned',
        uploaded_at: '2026-08-15T10:00:00Z',
        created_at: '2026-08-15T10:05:00Z',
      },
    ],
    source_observations: [],
    events: [
      {
        id: 'ev-1',
        organization_id: 'org-1',
        review_case_id: 'case-1',
        actor_user_id: 'user-admin-1',
        actor_display_name: 'System Admin',
        actor_role_label: 'Platform Admin',
        event_type: 'assigned',
        previous_status: null,
        new_status: 'new',
        message: 'Assigned to Dr. Anand Reviewer.',
        document_version_id: null,
        document_id: null,
        document_title: null,
        document_filename: null,
        document_processing_status: null,
        parent_event_id: null,
        created_at: '2026-11-26T08:05:00Z',
      },
    ],
    available_actions: ['request_clarification', 'resolve', 'mark_unsubstantiated', 'escalate', 'add_note'],
    disclaimer: 'This finding is a review candidate and does not establish fraud or misconduct.',
    ...overrides,
  }
}

describe('Phase 11 Reviewer Cases & Clarification UI', () => {
  beforeEach(() => {
    vi.restoreAllMocks()
    mockRole = 'REVIEWER'
  })

  it('renders ReviewerDashboard workload KPIs, scopes, and disclaimer', async () => {
    vi.spyOn(reviewCasesApi, 'getWorkload').mockResolvedValue({
      data: {
        total_assigned: 4,
        counts_by_status: {
          new: 1,
          under_review: 1,
          clarification_requested: 1,
          response_received: 1,
          resolved: 0,
          unsubstantiated: 0,
          escalated: 0,
        },
        recent_events: [],
      },
      request_id: 'req-1',
    })
    vi.spyOn(reviewCasesApi, 'list').mockResolvedValue({
      data: [sampleCaseItem()],
      meta: { page: 1, page_size: 8, total: 1, total_pages: 1 },
      request_id: 'req-2',
    })

    render(
      <MemoryRouter>
        <ReviewerDashboard />
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByText('Reviewer Dashboard')).toBeInTheDocument()
      expect(screen.getByText(/does not establish fraud or misconduct/i)).toBeInTheDocument()
      expect(screen.getByText('Community Water Access Initiative · Rural Drinking Water & Sanitation Grant 2026')).toBeInTheDocument()
    })
  })

  it('renders CaseQueue and CaseDetailPage and submits Resolve decision cleanly', async () => {
    vi.spyOn(reviewCasesApi, 'list').mockResolvedValue({
      data: [sampleCaseItem()],
      meta: { page: 1, page_size: 20, total: 1, total_pages: 1 },
      request_id: 'req-q',
    })

    render(
      <MemoryRouter initialEntries={['/review/cases']}>
        <Routes>
          <Route path="/review/cases" element={<CaseQueue />} />
        </Routes>
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Assigned Review Cases' })).toBeInTheDocument()
      expect(screen.getByText('RULE-01')).toBeInTheDocument()
      expect(screen.getByText('Open Case →')).toBeInTheDocument()
    })
    cleanup()

    const initialDetail = sampleCaseDetail({
      events: [
        ...sampleCaseDetail().events,
        {
          id: 'ev-note',
          organization_id: 'org-1',
          review_case_id: 'case-1',
          actor_user_id: 'user-rev-1',
          actor_display_name: 'Dr. Anand Reviewer',
          actor_role_label: 'Scoped Reviewer',
          event_type: 'note',
          previous_status: 'under_review',
          new_status: 'under_review',
          message: 'Checked vendor GST invoice cross-reference.',
          document_version_id: null,
          document_id: null,
          document_title: null,
          document_filename: null,
          document_processing_status: null,
          parent_event_id: null,
          created_at: '2026-11-26T09:05:00Z',
        },
      ],
    })
    vi.spyOn(reviewCasesApi, 'getDetail').mockResolvedValue({
      data: initialDetail,
      request_id: 'req-d',
    })
    const execSpy = vi.spyOn(reviewCasesApi, 'executeAction').mockResolvedValue({
      data: sampleCaseDetail({
        status: 'resolved',
        version: 3,
        closed_at: '2026-11-26T10:00:00Z',
        available_actions: [],
      }),
      request_id: 'req-a',
    })

    render(
      <MemoryRouter initialEntries={['/review/cases/case-1']}>
        <Routes>
          <Route path="/review/cases/:caseId" element={<CaseDetailPage />} />
        </Routes>
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByText('q2_expenditures.csv (Row 4)', { exact: false })).toBeInTheDocument()
      expect(screen.getByText('Hidden from NGO')).toBeInTheDocument()
      expect(screen.getByText('Pump Vendor Invoice')).toBeInTheDocument()
    })

    fireEvent.click(screen.getByRole('button', { name: 'Resolve' }))
    const textarea = await screen.findByLabelText(/Resolution Rationale/i)
    fireEvent.change(textarea, { target: { value: 'Confirmed debit note settled duplicate invoice.' } })
    fireEvent.click(screen.getByRole('button', { name: 'Confirm Resolve Decision' }))

    await waitFor(() => {
      expect(execSpy).toHaveBeenCalledWith(
        'case-1',
        expect.objectContaining({
          action: 'resolve',
          message: 'Confirmed debit note settled duplicate invoice.',
          expected_version: 2,
        })
      )
      expect(screen.getByText(/Terminal review decisions are immutable/i)).toBeInTheDocument()
    })
  })

  it('renders NGO Clarification inbox & detail without reviewer controls and submits response', async () => {
    mockRole = 'NGO_FINANCE'
    const clarItem = sampleCaseItem({
      status: 'clarification_requested',
      version: 3,
      clarification_rounds: 1,
      latest_clarification_message: 'Please attach vendor credit note for INV-2026-088.',
    })
    vi.spyOn(ngoClarificationsApi, 'list').mockResolvedValue({
      data: [clarItem],
      meta: { page: 1, page_size: 20, total: 1, total_pages: 1 },
      request_id: 'req-nl',
    })

    render(
      <MemoryRouter initialEntries={['/dashboard/org-1/clarifications']}>
        <Routes>
          <Route path="/dashboard/:organizationId/clarifications" element={<ClarificationsPage />} />
        </Routes>
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByText(/1 review case\(s\) awaiting an NGO clarification response/i)).toBeInTheDocument()
      expect(screen.getByText('Submit Response →')).toBeInTheDocument()
    })
    cleanup()

    vi.spyOn(ngoClarificationsApi, 'getDetail').mockResolvedValue({
      data: sampleCaseDetail({
        status: 'clarification_requested',
        version: 3,
        events: [
          {
            id: 'ev-clar-1',
            organization_id: 'org-1',
            review_case_id: 'case-1',
            actor_user_id: 'user-rev-1',
            actor_display_name: 'Dr. Anand Reviewer',
            actor_role_label: 'Scoped Reviewer',
            event_type: 'clarification_requested',
            previous_status: 'under_review',
            new_status: 'clarification_requested',
            message: 'Please attach vendor credit note for INV-2026-088.',
            document_version_id: null,
            document_id: null,
            document_title: null,
            document_filename: null,
            document_processing_status: null,
            parent_event_id: null,
            created_at: '2026-11-26T09:30:00Z',
          },
        ],
        available_actions: ['submit_ngo_response'],
      }),
      request_id: 'req-nd',
    })
    vi.spyOn(documentsApi, 'list').mockResolvedValue({
      data: [],
      meta: { page: 1, page_size: 50, total: 0, total_pages: 0 },
      request_id: 'req-docs',
    })
    const respSpy = vi.spyOn(ngoClarificationsApi, 'submitResponse').mockResolvedValue({
      data: sampleCaseDetail({ status: 'response_received', version: 4 }),
      request_id: 'req-nr',
    })

    render(
      <MemoryRouter initialEntries={['/dashboard/org-1/clarifications/case-1']}>
        <Routes>
          <Route
            path="/dashboard/:organizationId/clarifications/:caseId"
            element={<ClarificationDetailPage />}
          />
        </Routes>
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(
        screen.getByRole('heading', { name: 'Submit Clarification Response' })
      ).toBeInTheDocument()
      // NGO must NEVER see reviewer-only decision controls
      expect(screen.queryByRole('button', { name: 'Escalate' })).not.toBeInTheDocument()
      expect(screen.queryByRole('button', { name: 'Resolve' })).not.toBeInTheDocument()
    })

    const replyInput = screen.getByLabelText(/Explanation \/ Clarification Response/i)
    fireEvent.change(replyInput, { target: { value: 'Vendor issued revised settlement note.' } })
    fireEvent.click(screen.getByRole('button', { name: 'Submit Clarification Response' }))

    await waitFor(() => {
      expect(respSpy).toHaveBeenCalledWith(
        'org-1',
        'case-1',
        expect.objectContaining({
          message: 'Vendor issued revised settlement note.',
          clarification_event_id: 'ev-clar-1',
          expected_version: 3,
        })
      )
    })
  })

  it('supports opening review case from FindingDetailPage and assigning reviewer in AdminDashboard', async () => {
    mockRole = 'NGO_FINANCE'
    vi.spyOn(reconciliationApi, 'getFinding').mockResolvedValue({
      data: {
        id: 'finding-1',
        rule_run_id: 'run-1',
        organization_id: 'org-1',
        grant_id: 'grant-1',
        finding_fingerprint: 'b'.repeat(64),
        rule_code: 'RULE-01',
        rule_version: '1.0',
        summary: 'Duplicate invoice detected.',
        observed_amount: '150000.00',
        expected_amount: '75000.00',
        difference_amount: '75000.00',
        calculation_details: {},
        created_at: '2026-11-26T08:00:00Z',
        finding_records_count: 0,
        finding_records: [],
        review_case_id: null,
        review_case_status: null,
      },
      request_id: 'req-f',
    })
    const openSpy = vi.spyOn(reconciliationApi, 'createCaseForFinding').mockResolvedValue({
      data: {
        id: 'case-created-1',
        organization_id: 'org-1',
        finding_id: 'finding-1',
        assigned_reviewer_user_id: null,
        status: 'new',
        version: 1,
        created_at: '2026-11-26T08:10:00Z',
        updated_at: '2026-11-26T08:10:00Z',
        closed_at: null,
      },
      request_id: 'req-c',
    })

    render(
      <MemoryRouter initialEntries={['/dashboard/org-1/reconciliations/run-1/findings/finding-1']}>
        <Routes>
          <Route
            path="/dashboard/:organizationId/reconciliations/:runId/findings/:findingId"
            element={<FindingDetailPage />}
          />
        </Routes>
      </MemoryRouter>
    )

    const openBtn = await screen.findByRole('button', { name: 'Open Review Case' })
    fireEvent.click(openBtn)

    await waitFor(() => {
      expect(openSpy).toHaveBeenCalledWith('org-1', 'finding-1')
      expect(screen.getByText('Open Review Case →')).toBeInTheDocument()
    })
    cleanup()

    // Platform Admin Case Assignment tab
    mockRole = 'PLATFORM_ADMIN'
    vi.spyOn(adminApi, 'listUsers').mockResolvedValue({
      data: [
        {
          id: 'user-rev-1',
          email: 'reviewer@audit.gov.in',
          display_name: 'Dr. Anand Reviewer',
          status: 'active',
          last_login_at: null,
          created_at: '2026-11-26T00:00:00Z',
          updated_at: '2026-11-26T00:00:00Z',
        },
      ],
      count: 1,
      request_id: 'req-u',
    })
    vi.spyOn(adminApi, 'listReviewerAssignments').mockResolvedValue({
      data: [
        {
          id: 'ra-1',
          reviewer_user_id: 'user-rev-1',
          organization_id: 'org-1',
          scope_type: 'organization',
          grant_id: null,
          project_id: null,
          assigned_by: 'user-admin-1',
          created_at: '2026-11-26T00:00:00Z',
          revoked_at: null,
        },
      ],
      count: 1,
      request_id: 'req-ra',
    })
    vi.spyOn(organizationsApi, 'list').mockResolvedValue({
      data: [],
      count: 0,
      request_id: 'req-orgs',
    })
    vi.spyOn(adminReviewCasesApi, 'list').mockResolvedValue({
      data: [
        {
          id: 'case-1',
          organization_id: 'org-1',
          organization_name: 'Community Water Access Initiative',
          finding_id: 'finding-1',
          grant_id: 'grant-1',
          grant_name: 'Rural Drinking Water Grant',
          rule_code: 'RULE-05',
          status: 'new',
          version: 1,
          assigned_reviewer_user_id: null,
          assigned_reviewer_name: null,
          requires_grant_or_org_scope: true,
          project_ids: [],
          created_at: '2026-11-26T08:00:00Z',
          updated_at: '2026-11-26T08:00:00Z',
          closed_at: null,
        },
      ],
      request_id: 'req-ac',
    })
    const assignSpy = vi.spyOn(adminReviewCasesApi, 'assign').mockResolvedValue({
      data: {
        id: 'case-1',
        organization_id: 'org-1',
        finding_id: 'finding-1',
        assigned_reviewer_user_id: 'user-rev-1',
        status: 'new',
        version: 2,
        created_at: '2026-11-26T08:00:00Z',
        updated_at: '2026-11-26T08:05:00Z',
        closed_at: null,
      },
      request_id: 'req-asg',
    })

    render(
      <MemoryRouter>
        <AdminDashboard />
      </MemoryRouter>
    )

    fireEvent.click(screen.getByText('Reviewer Assignments'))
    const select = await screen.findByLabelText('Select reviewer for case case-1')
    fireEvent.change(select, { target: { value: 'user-rev-1' } })
    fireEvent.click(screen.getByRole('button', { name: 'Assign' }))

    await waitFor(() => {
      expect(assignSpy).toHaveBeenCalledWith('case-1', { reviewer_user_id: 'user-rev-1' })
    })
  })
})
