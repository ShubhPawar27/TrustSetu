import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import {
  disclosuresApi,
  moderationApi,
  type DisclosureDetailDto,
  type DisclosureListItemDto,
  type EligibleFactsCatalogDto,
} from '@/lib/api'
import { PrivateRoute } from '@/features/auth/PrivateRoute'
import { DisclosuresPage } from '@/pages/ngo/DisclosuresPage'
import { DisclosureDetailPage } from '@/pages/ngo/DisclosureDetailPage'
import { ModerationQueuePage } from '@/pages/moderator/ModerationQueuePage'
import { ModerationDetailPage } from '@/pages/moderator/ModerationDetailPage'

let mockActor: 'NGO_ADMIN' | 'NGO_FINANCE' | 'PUBLICATION_MODERATOR' = 'NGO_ADMIN'

vi.mock('@/features/auth/AuthContext', () => ({
  useAuth: () => {
    if (mockActor === 'PUBLICATION_MODERATOR') {
      return {
        isLoading: false,
        user: {
          id: 'user-mod-1',
          email: 'moderator@janvishwas.org',
          display_name: 'Meera Nair (Publication Moderator)',
          platform_roles: ['PUBLICATION_MODERATOR'],
          organization_memberships: [],
          reviewer_assignments: [],
        },
        logout: vi.fn(),
      }
    }
    return {
      isLoading: false,
      user: {
        id: mockActor === 'NGO_ADMIN' ? 'user-ngo-admin' : 'user-ngo-fin',
        email:
          mockActor === 'NGO_ADMIN'
            ? 'admin@communitywater.org'
            : 'finance@communitywater.org',
        display_name: mockActor === 'NGO_ADMIN' ? 'Arjun NGO Admin' : 'Priya Finance',
        platform_roles: [],
        organization_memberships: [
          {
            organization_id: 'org-1',
            organization_name: 'Community Water Access Initiative',
            role: mockActor,
          },
        ],
        reviewer_assignments: [],
      },
      logout: vi.fn(),
    }
  },
}))

function renderWithQuery(ui: React.ReactElement, initialEntries: string[] = ['/']) {
  const qc = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
      mutations: { retry: false },
    },
  })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
    </QueryClientProvider>
  )
}

function sampleListItem(overrides: Partial<DisclosureListItemDto> = {}): DisclosureListItemDto {
  return {
    id: 'snap-1',
    organization_id: 'org-1',
    organization_name: 'Community Water Access Initiative',
    version_number: 2,
    version: 1,
    status: 'draft',
    public_name: 'Community Water Access Initiative',
    public_state: 'Maharashtra',
    public_district: 'Pune',
    public_sector: 'Water & Sanitation',
    reporting_period_start: '2025-04-01',
    reporting_period_end: '2026-03-31',
    item_count: 1,
    source_completeness_summary: { REVIEWED_FOR_CONSISTENCY: 1 },
    moderation_reason: null,
    submitted_at: null,
    approved_at: null,
    published_at: null,
    retracted_at: null,
    created_at: '2026-11-26T00:00:00Z',
    updated_at: '2026-11-26T00:00:00Z',
    ...overrides,
  }
}

function sampleDetail(overrides: Partial<DisclosureDetailDto> = {}): DisclosureDetailDto {
  const base = sampleListItem(overrides)
  return {
    ...base,
    public_description: 'Rural drinking water infrastructure across Pune district.',
    submitted_by: null,
    approved_by: null,
    retracted_by: null,
    items: [
      {
        id: 'item-1',
        organization_id: 'org-1',
        snapshot_id: base.id,
        item_type: 'funding_award',
        label: 'Total Sanctioned Grant Awards',
        amount_value: '1200000.00',
        text_value: null,
        currency: 'INR',
        source_record_id: 'src-1',
        public_source_name: 'Grant Agreement & Sanction Record',
        public_source_status: 'REVIEWED_FOR_CONSISTENCY',
        public_source_date: '2026-04-15',
        public_source_url: null,
        created_at: '2026-11-26T00:00:00Z',
      },
    ],
    public_preview: {
      organization: {
        id: 'org-1',
        public_name: base.public_name,
        public_state: base.public_state,
        public_district: base.public_district,
        public_sector: base.public_sector,
        public_description: 'Rural drinking water infrastructure across Pune district.',
      },
      publication: {
        version_number: base.version_number,
        published_at: base.published_at ?? '',
        reporting_period_start: base.reporting_period_start,
        reporting_period_end: base.reporting_period_end,
        status: base.status,
      },
      funding: [
        {
          item_type: 'funding_award',
          label: 'Total Sanctioned Grant Awards',
          amount_value: '1200000.00',
          text_value: null,
          currency: 'INR',
          source_status: 'REVIEWED_FOR_CONSISTENCY',
          source_name: 'Grant Agreement & Sanction Record',
          source_date: '2026-04-15',
        },
      ],
      expenditure: [],
      projects: [],
      transparency_indicators: [],
      registrations: [],
      sources: [
        {
          source_name: 'Grant Agreement & Sanction Record',
          source_status: 'REVIEWED_FOR_CONSISTENCY',
          source_date: '2026-04-15',
        },
      ],
    },
    privacy_checks: [
      {
        check_id: 'PRIVACY_TEXT_SCAN',
        label: 'Public snapshot text passed allowlist and restricted PII scans.',
        passed: true,
        details: [],
      },
    ],
    current_published_comparison: null,
    available_actions: ['edit', 'submit'],
    ...overrides,
  }
}

function sampleFacts(): EligibleFactsCatalogDto {
  return {
    organization_defaults: {
      public_name: 'Community Water Access Initiative',
      public_state: 'Maharashtra',
      public_district: 'Pune',
      public_sector: 'Water & Sanitation',
      public_description: 'Clean water access',
      registration_reference: 'MH/2018/001234',
    },
    financial_summary: {
      currency: 'INR',
      total_projects: 1,
      active_projects: 1,
      total_grants: 1,
      active_grants: 1,
      total_awarded: '1200000.00',
      total_received: '1000000.00',
      undisbursed_award: '200000.00',
      total_allocated: '900000.00',
      unallocated_award: '300000.00',
      recognized_expenditure: '760000.00',
      remaining_award: '440000.00',
      remaining_received_funds: '240000.00',
      expenditure_status: 'posted_records_available',
      posted_expenditure_count: 5,
      grant_breakdown: [],
      project_breakdown: [],
      category_allocations: [],
    },
    projects: [],
    source_records: [
      {
        id: 'src-1',
        source_type: 'ngo_submission',
        source_name: 'Grant Agreement & Sanction Record',
        source_status: 'NGO_SUBMITTED',
        observed_at: '2026-04-15T00:00:00Z',
        reporting_period_start: '2025-04-01',
        reporting_period_end: '2026-03-31',
        source_url: null,
      },
    ],
  }
}

describe('Phase 12 Controlled Disclosure & Moderation UI', () => {
  beforeEach(() => {
    cleanup()
    vi.restoreAllMocks()
    mockActor = 'NGO_ADMIN'
  })

  it('NGO_ADMIN views disclosure list and creates a new draft; NGO_FINANCE sees read-only notice', async () => {
    vi.spyOn(disclosuresApi, 'list').mockResolvedValue({
      data: [sampleListItem({ status: 'returned', moderation_reason: 'Clarify FY period' })],
      request_id: 'r1',
    })

    const { unmount } = renderWithQuery(
      <Routes>
        <Route path="/dashboard/:organizationId/disclosures" element={<DisclosuresPage />} />
      </Routes>,
      ['/dashboard/org-1/disclosures']
    )

    expect(await screen.findByText(/Clarify FY period/)).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Create Disclosure Draft' })).toBeInTheDocument()
    unmount()

    mockActor = 'NGO_FINANCE'
    renderWithQuery(
      <Routes>
        <Route path="/dashboard/:organizationId/disclosures" element={<DisclosuresPage />} />
      </Routes>,
      ['/dashboard/org-1/disclosures']
    )

    expect(await screen.findByText(/Read-only access:/)).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Create Disclosure Draft' })).not.toBeInTheDocument()
  })

  it('NGO_ADMIN previews exact JANVISHWAS view and confirms submission for moderation', async () => {
    vi.spyOn(disclosuresApi, 'getDetail').mockResolvedValue({
      data: sampleDetail(),
      request_id: 'r2',
    })
    vi.spyOn(disclosuresApi, 'getEligibleFacts').mockResolvedValue({
      data: sampleFacts(),
      request_id: 'r3',
    })
    const submitSpy = vi.spyOn(disclosuresApi, 'submit').mockResolvedValue({
      data: sampleDetail({ status: 'submitted', available_actions: [] }),
      request_id: 'r4',
    })

    renderWithQuery(
      <Routes>
        <Route
          path="/dashboard/:organizationId/disclosures/:snapshotId"
          element={<DisclosureDetailPage />}
        />
      </Routes>,
      ['/dashboard/org-1/disclosures/snap-1']
    )

    expect(await screen.findByText('Exact JANVISHWAS Public Preview')).toBeInTheDocument()
    expect(screen.getByText(/Award: ₹12,00,000\.00/)).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Submit for Moderation' }))
    expect(await screen.findByText('Submit Disclosure for Moderation?')).toBeInTheDocument()
    fireEvent.click(screen.getByRole('button', { name: 'Confirm Submission' }))

    await waitFor(() => {
      expect(submitSpy).toHaveBeenCalledWith('org-1', 'snap-1', {
        confirm: true,
        expected_version: 1,
      })
    })
  })

  it('ModerationQueuePage renders workload counts and submitted queue items', async () => {
    mockActor = 'PUBLICATION_MODERATOR'
    vi.spyOn(moderationApi, 'list').mockResolvedValue({
      data: [sampleListItem({ status: 'submitted', version_number: 2 })],
      meta: {
        page: 1,
        page_size: 20,
        total: 1,
        total_pages: 1,
        counts_by_status: {
          submitted: 3,
          returned: 1,
          published: 2,
          superseded: 1,
          retracted: 0,
        },
      },
      request_id: 'r5',
    })

    renderWithQuery(
      <Routes>
        <Route path="/moderation/disclosures" element={<ModerationQueuePage />} />
      </Routes>,
      ['/moderation/disclosures']
    )

    expect(await screen.findByText('Publication Moderation Queue')).toBeInTheDocument()
    expect(await screen.findByText('Community Water Access Initiative (v2)')).toBeInTheDocument()
    expect(screen.getByText('3')).toBeInTheDocument()
  })

  it('ModerationDetailPage supports diff view, approve, and return while preserving typed reason on error', async () => {
    mockActor = 'PUBLICATION_MODERATOR'
    vi.spyOn(moderationApi, 'getDetail').mockResolvedValue({
      data: sampleDetail({
        status: 'submitted',
        available_actions: ['approve', 'return_for_correction'],
        current_published_comparison: {
          current_published_snapshot_id: 'snap-old',
          current_published_version_number: 1,
          current_published_at: '2026-11-25T00:00:00Z',
          period_changed: false,
          identity_changed: false,
          added_items: [],
          removed_items: [],
          unchanged_count: 0,
          changed_items: [
            {
              item_type: 'funding_award',
              label: 'Total Sanctioned Grant Awards',
              previous_amount: '1000000.00',
              proposed_amount: '1200000.00',
              previous_text: null,
              proposed_text: null,
              previous_source_status: 'NGO_SUBMITTED',
              proposed_source_status: 'REVIEWED_FOR_CONSISTENCY',
            },
          ],
        },
      }),
      request_id: 'r6',
    })

    const returnSpy = vi
      .spyOn(moderationApi, 'returnSnapshot')
      .mockRejectedValueOnce({
        response: { data: { error: { message: 'Temporary server conflict' } } },
      })
      .mockResolvedValueOnce({
        data: sampleDetail({
          status: 'returned',
          moderation_reason: 'Need FY breakdown',
          available_actions: [],
        }),
        request_id: 'r7',
      })

    renderWithQuery(
      <Routes>
        <Route path="/moderation/disclosures/:snapshotId" element={<ModerationDetailPage />} />
      </Routes>,
      ['/moderation/disclosures/snap-1']
    )

    expect(await screen.findByText(/Comparison vs Live Published Snapshot/)).toBeInTheDocument()
    expect(screen.getByText(/1000000\.00 → 1200000\.00/)).toBeInTheDocument()

    fireEvent.click(screen.getByRole('button', { name: 'Return for Correction' }))
    const textarea = await screen.findByLabelText('Written Moderation Feedback (Required)')
    fireEvent.change(textarea, { target: { value: 'Need FY breakdown' } })
    fireEvent.click(screen.getByRole('button', { name: 'Submit Return Feedback' }))

    expect(await screen.findByText(/Temporary server conflict/)).toBeInTheDocument()
    // Typed feedback is preserved across error
    expect((screen.getByLabelText('Written Moderation Feedback (Required)') as HTMLTextAreaElement).value).toBe(
      'Need FY breakdown'
    )

    fireEvent.click(screen.getByRole('button', { name: 'Submit Return Feedback' }))
    await waitFor(() => {
      expect(returnSpy).toHaveBeenCalledTimes(2)
    })
  })

  it('PrivateRoute blocks NGO_ADMIN from /moderation/disclosures and grants access to PUBLICATION_MODERATOR', async () => {
    mockActor = 'NGO_ADMIN'
    const { unmount } = renderWithQuery(
      <Routes>
        <Route element={<PrivateRoute requiredRole="moderator" />}>
          <Route path="/moderation/disclosures" element={<div>Moderation Workspace</div>} />
        </Route>
      </Routes>,
      ['/moderation/disclosures']
    )
    expect(await screen.findByText('Access Denied (403)')).toBeInTheDocument()
    expect(screen.queryByText('Moderation Workspace')).not.toBeInTheDocument()
    unmount()

    mockActor = 'PUBLICATION_MODERATOR'
    renderWithQuery(
      <Routes>
        <Route element={<PrivateRoute requiredRole="moderator" />}>
          <Route path="/moderation/disclosures" element={<div>Moderation Workspace</div>} />
        </Route>
      </Routes>,
      ['/moderation/disclosures']
    )
    expect(await screen.findByText('Moderation Workspace')).toBeInTheDocument()
  })
})
