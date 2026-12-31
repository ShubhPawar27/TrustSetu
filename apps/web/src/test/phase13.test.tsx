import { cleanup, fireEvent, render, screen } from '@testing-library/react'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { MemoryRouter, Route, Routes } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { publicApi, type PublicNgoDetail, type PublicNgoSummary } from '@/lib/api'
import { PublicShell } from '@/app/shells/PublicShell'
import { JanvishwasHomePage } from '@/features/janvishwas/pages/JanvishwasHomePage'
import { NgoDirectoryPage } from '@/features/janvishwas/pages/NgoDirectoryPage'
import { NgoTransparencyProfilePage } from '@/features/janvishwas/pages/NgoTransparencyProfilePage'

function renderPublic(ui: React.ReactElement, initialEntries: string[] = ['/']) {
  const qc = new QueryClient({
    defaultOptions: {
      queries: { retry: false },
    },
  })
  return render(
    <QueryClientProvider client={qc}>
      <MemoryRouter initialEntries={initialEntries}>{ui}</MemoryRouter>
    </QueryClientProvider>
  )
}

function sampleSummary(overrides: Partial<PublicNgoSummary> = {}): PublicNgoSummary {
  return {
    organization_id: '11111111-1111-1111-1111-111111111111',
    public_name: 'Community Water Access Initiative',
    public_state: 'Maharashtra',
    public_district: 'Amravati',
    public_sector: 'Rural Water & Sanitation',
    public_description: 'Community-led drinking water access in drought-prone villages.',
    published_at: '2026-11-26T10:00:00Z',
    reporting_period_start: '2026-04-01',
    reporting_period_end: '2027-03-31',
    ...overrides,
  }
}

function sampleProfile(overrides: Partial<PublicNgoDetail> = {}): PublicNgoDetail {
  return {
    organization: {
      id: '11111111-1111-1111-1111-111111111111',
      public_name: 'Community Water Access Initiative',
      public_state: 'Maharashtra',
      public_district: 'Amravati',
      public_sector: 'Rural Water & Sanitation',
      public_description: 'Community-led drinking water access.',
    },
    publication: {
      snapshot_id: '99999999-9999-9999-9999-999999999999',
      version_number: 1,
      published_at: '2026-11-26T10:00:00Z',
      reporting_period_start: '2026-04-01',
      reporting_period_end: '2027-03-31',
    },
    reporting_period: {
      start_date: '2026-04-01',
      end_date: '2027-03-31',
      label: '2026-04-01 to 2027-03-31',
    },
    funding: [
      {
        item_type: 'funding_award',
        label: 'Total Grant Award (FY 2026-27)',
        amount_value: '1200000.00',
        text_value: null,
        currency: 'INR',
        source_status: 'REVIEWED_FOR_CONSISTENCY',
        source_name: 'Jal Jeevan Grant Agreement',
        source_date: '2026-04-10',
      },
      {
        item_type: 'funding_receipt',
        label: 'Funds Received to Date',
        amount_value: '1000000.00',
        text_value: null,
        currency: 'INR',
        source_status: 'REVIEWED_FOR_CONSISTENCY',
        source_name: 'Bank Confirmation Advice',
        source_date: '2026-05-01',
      },
    ],
    expenditure: [
      {
        item_type: 'expenditure_total',
        label: 'Recognized Expenditure',
        amount_value: '760000.00',
        text_value: null,
        currency: 'INR',
        source_status: 'REVIEWED_FOR_CONSISTENCY',
        source_name: 'Audited Quarterly Utilization Report',
        source_date: '2026-09-30',
      },
    ],
    projects: [
      {
        item_type: 'project_summary',
        label: 'Amravati Drinking Water Supply',
        amount_value: null,
        text_value: '12 villages covered.',
        currency: null,
        source_status: 'NGO_SUBMITTED',
        source_name: 'Annual Progress Report',
        source_date: '2026-10-15',
      },
    ],
    transparency_indicators: [
      {
        item_type: 'disclosure_availability',
        label: 'FCRA Information Status',
        amount_value: null,
        text_value: 'FCRA information not assessed in this disclosure; absence does not imply non-compliance.',
        currency: null,
        source_status: 'NOT_ASSESSED',
        source_name: 'JANVISHWAS Snapshot Completeness Descriptor',
        source_date: '2026-11-26',
      },
    ],
    registrations: [],
    sources: [
      {
        source_name: 'Jal Jeevan Grant Agreement',
        source_status: 'REVIEWED_FOR_CONSISTENCY',
        source_date: '2026-04-10',
        source_url: 'https://example.org/grants/jal-jeevan',
      },
    ],
    ...overrides,
  }
}

describe('Phase 13 JANVISHWAS Public Portal UI & Accessibility', () => {
  beforeEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('PUB-01 JanvishwasHomePage renders live facets, skip link, source explanations, and forwards search', async () => {
    vi.spyOn(publicApi, 'getFacets').mockResolvedValue({
      data: {
        published_ngos_count: 1,
        states: ['Maharashtra'],
        sectors: ['Rural Water & Sanitation'],
        districts_by_state: { Maharashtra: ['Amravati'] },
      },
      request_id: 'req-f',
    })
    vi.spyOn(publicApi, 'searchNgos').mockResolvedValue({
      data: [sampleSummary()],
      meta: { page: 1, page_size: 3, total: 1, total_pages: 1 },
      request_id: 'req-s',
    })

    renderPublic(
      <Routes>
        <Route element={<PublicShell />}>
          <Route path="/" element={<JanvishwasHomePage />} />
          <Route path="/ngos" element={<div data-testid="dir-target">Directory Target</div>} />
        </Route>
      </Routes>,
      ['/']
    )

    expect(screen.getByText('Skip to main content')).toHaveAttribute('href', '#main-content')
    expect(await screen.findByText('Discover Approved NGO Transparency Disclosures')).toBeInTheDocument()
    expect(await screen.findByText('Community Water Access Initiative')).toBeInTheDocument()

    const searchInput = screen.getByLabelText('NGO Name')
    fireEvent.change(searchInput, { target: { value: 'Community Water' } })
    fireEvent.click(screen.getByRole('button', { name: 'Search NGOs' }))

    expect(await screen.findByTestId('dir-target')).toBeInTheDocument()
  })

  it('distinguishes an unavailable public directory from a confirmed empty publication list', async () => {
    vi.spyOn(publicApi, 'getFacets').mockRejectedValue(new Error('offline'))
    vi.spyOn(publicApi, 'searchNgos').mockRejectedValueOnce(new Error('offline')).mockResolvedValue({
      data: [], meta: { page: 1, page_size: 3, total: 0, total_pages: 0 }, request_id: 'empty',
    })
    renderPublic(<JanvishwasHomePage />)
    expect(await screen.findByText('Unable to load disclosure data')).toBeInTheDocument()
    expect(screen.queryByText(/No approved NGO disclosures/)).toBeNull()
    expect(screen.queryByText(/0 published NGOs/)).toBeNull()
    fireEvent.click(screen.getByRole('button', { name: 'Retry' }))
    expect(await screen.findByText(/No approved NGO disclosures/)).toBeInTheDocument()
  })

  it('PUB-02 NgoDirectoryPage filters by state/district/sector, handles 429 rate limit and empty states', async () => {
    vi.spyOn(publicApi, 'getFacets').mockResolvedValue({
      data: {
        published_ngos_count: 1,
        states: ['Maharashtra'],
        sectors: ['Rural Water & Sanitation'],
        districts_by_state: { Maharashtra: ['Amravati'] },
      },
      request_id: 'req-f2',
    })
    vi.spyOn(publicApi, 'searchNgos')
      .mockResolvedValueOnce({
        data: [sampleSummary()],
        meta: { page: 1, page_size: 20, total: 1, total_pages: 1 },
        request_id: 'req-d1',
      })
      .mockRejectedValueOnce({
        response: { status: 429, headers: { 'retry-after': '12' } },
      })

    renderPublic(
      <Routes>
        <Route path="/ngos" element={<NgoDirectoryPage />} />
      </Routes>,
      ['/ngos']
    )

    expect(await screen.findByText('1 published NGO found')).toBeInTheDocument()
    expect(screen.getByLabelText('District')).toBeInTheDocument()

    fireEvent.change(screen.getByLabelText('District'), { target: { value: 'Amravati' } })
    expect(await screen.findByText(/Please retry after 12 seconds/)).toBeInTheDocument()
  })

  it('PUB-03..07 NgoTransparencyProfilePage renders Golden INR amounts, accessible chart table, missing vs 0, and FCRA neutrality', async () => {
    vi.spyOn(publicApi, 'getNgoProfile').mockResolvedValue({
      data: sampleProfile(),
      request_id: 'req-p1',
    })

    renderPublic(
      <Routes>
        <Route path="/ngos/:organizationId" element={<NgoTransparencyProfilePage />} />
      </Routes>,
      ['/ngos/11111111-1111-1111-1111-111111111111']
    )

    expect(
      await screen.findByRole('heading', { name: 'Community Water Access Initiative' })
    ).toBeInTheDocument()
    expect(screen.getByText('Grant Awarded (Approved)')).toBeInTheDocument()
    expect(screen.getByText('Actual Funding Received')).toBeInTheDocument()
    expect(screen.getAllByText(/₹12,00,000\.00/).length).toBeGreaterThanOrEqual(1)
    expect(screen.getAllByText(/₹10,00,000\.00/).length).toBeGreaterThanOrEqual(1)
    expect(screen.getAllByText(/₹7,60,000\.00/).length).toBeGreaterThanOrEqual(1)

    // Toggle funding chart data table
    const tableButtons = screen.getAllByRole('button', { name: 'View data table' })
    fireEvent.click(tableButtons[0])
    expect(screen.getByText('Published Funding vs. Expenditure Comparison — Unit: INR (₹) · Period: 2026-04-01 to 2027-03-31')).toBeInTheDocument()

    // Projects & Neutral FCRA status
    expect(screen.getByText('Amravati Drinking Water Supply')).toBeInTheDocument()
    expect(screen.getByText(/absence does not imply non-compliance/)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /Open Public Reference/ })).toHaveAttribute(
      'rel',
      'noopener noreferrer'
    )
  })

  it('AT-15 & AT-14 Missing fields show Not available (never 0) and unpublished/retracted 404 renders safe message', async () => {
    vi.spyOn(publicApi, 'getNgoProfile')
      .mockResolvedValueOnce({
        data: sampleProfile({
          funding: [],
          expenditure: [
            {
              item_type: 'expenditure_total',
              label: 'Explicit Zero Spend',
              amount_value: '0.00',
              text_value: null,
              currency: 'INR',
              source_status: 'NGO_SUBMITTED',
              source_name: 'Signed Declaration',
              source_date: '2026-11-01',
            },
          ],
        }),
        request_id: 'req-zero',
      })
      .mockRejectedValueOnce({ response: { status: 404 } })

    const { unmount } = renderPublic(
      <Routes>
        <Route path="/ngos/:organizationId" element={<NgoTransparencyProfilePage />} />
      </Routes>,
      ['/ngos/11111111-1111-1111-1111-111111111111']
    )

    expect((await screen.findAllByText('Explicit Zero Spend')).length).toBeGreaterThanOrEqual(1)
    expect(screen.getAllByText('Not available').length).toBeGreaterThanOrEqual(2)
    expect(screen.getAllByText('₹0.00').length).toBeGreaterThanOrEqual(1)
    unmount()

    renderPublic(
      <Routes>
        <Route path="/ngos/:organizationId" element={<NgoTransparencyProfilePage />} />
      </Routes>,
      ['/ngos/22222222-2222-2222-2222-222222222222']
    )
    expect(await screen.findByText('Published NGO profile unavailable')).toBeInTheDocument()
  })
})
