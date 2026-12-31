import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { AskAssistantPanel } from '@/features/askjanvishwas/components/AskAssistantPanel'
import { AskJanvishwasPage } from '@/features/askjanvishwas/pages/AskJanvishwasPage'
import { askjanvishwasApi, type AskAnswerDto } from '@/lib/api'

const MOCK_GCW_ANSWER: AskAnswerDto = {
  status: 'answered',
  answerability_status: 'answered',
  answer:
    'Golden Community Water reported INR 760,000.00 in total disclosed expenditure for 2025-04-01 to 2026-03-31 (snapshot v2) [CIT-01].',
  organization_id: '11111111-1111-4111-8111-111111111101',
  resolved_public_organization: {
    organization_id: '11111111-1111-4111-8111-111111111101',
    public_name: 'Golden Community Water',
    public_state: 'Maharashtra',
    public_district: 'Pune',
    public_sector: 'Water & Sanitation',
    reporting_period_start: '2025-04-01',
    reporting_period_end: '2026-03-31',
    published_at: '2026-05-10T10:00:00Z',
    snapshot_version: 2,
  },
  clarification_choices: [],
  snapshot_version: 2,
  reporting_period: {
    start_date: '2025-04-01',
    end_date: '2026-03-31',
    label: '2025-04-01 to 2026-03-31',
  },
  published_at: '2026-05-10T10:00:00Z',
  publication_timestamp: '2026-05-10T10:00:00Z',
  sources: [
    {
      citation_id: 'CIT-01',
      organization_id: '11111111-1111-4111-8111-111111111101',
      snapshot_id: 'snap-gcw-v2',
      snapshot_version: 2,
      source_name: 'GrantTrace Summary v2',
      source_status: 'NGO_SUBMITTED',
      source_date: '2026-05-10',
      reporting_period: '2025-04-01 to 2026-03-31',
      source_url: null,
      profile_path: '/ngos/11111111-1111-4111-8111-111111111101',
      chunk_type: 'expenditure_fact',
    },
  ],
  citations: [
    {
      citation_id: 'CIT-01',
      organization_id: '11111111-1111-4111-8111-111111111101',
      snapshot_id: 'snap-gcw-v2',
      snapshot_version: 2,
      source_name: 'GrantTrace Summary v2',
      source_status: 'NGO_SUBMITTED',
      source_date: '2026-05-10',
      reporting_period: '2025-04-01 to 2026-03-31',
      source_url: null,
      profile_path: '/ngos/11111111-1111-4111-8111-111111111101',
      chunk_type: 'expenditure_fact',
    },
  ],
  financial_facts: [
    {
      citation_id: 'CIT-01',
      fact_type: 'expenditure_total',
      label: 'Total Disclosed Expenditure',
      amount_inr: 'INR 760,000.00',
      text_value: null,
      currency: 'INR',
      reporting_period: '2025-04-01 to 2026-03-31',
      source_name: 'GrantTrace Summary v2',
      source_status: 'NGO_SUBMITTED',
      source_date: '2026-05-10',
    },
  ],
  intent: 'EXPENDITURE_TOTAL',
  language: 'en',
  generation_method: 'hybrid_deterministic',
  provider_name: 'deterministic',
  model_version: null,
  prompt_version: null,
  limitations: [],
  suggested_follow_up_questions: ['Break down expenditure categories for Golden Community Water'],
  disclaimer:
    'Information is grounded solely in current moderator-approved JANVISHWAS public disclosures.',
  conversation_id: 'conv_test123',
}

describe('Phase 15.4 AskJANVISHWAS Citizen UI', () => {
  beforeEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('submits pinned NGO question, renders INR facts, citations, and clears conversation', async () => {
    const askSpy = vi.spyOn(askjanvishwasApi, 'askNgo').mockResolvedValue({
      data: MOCK_GCW_ANSWER,
      request_id: 'req-1',
    })
    const clearSpy = vi.spyOn(askjanvishwasApi, 'clearConversation').mockResolvedValue({
      data: { conversation_id: 'conv_test123', cleared: true },
      request_id: 'req-2',
    })

    render(
      <MemoryRouter>
        <AskAssistantPanel
          organizationId="11111111-1111-4111-8111-111111111101"
          organizationName="Golden Community Water"
        />
      </MemoryRouter>
    )

    const input = screen.getByLabelText('Ask a question about published NGO disclosures')
    fireEvent.change(input, { target: { value: 'What is total expenditure?' } })
    fireEvent.click(screen.getByRole('button', { name: 'Ask JANVISHWAS' }))

    await waitFor(() => {
      expect(askSpy).toHaveBeenCalledWith(
        '11111111-1111-4111-8111-111111111101',
        expect.objectContaining({ question: 'What is total expenditure?', language: 'en' })
      )
    })

    expect(screen.getByText('Grounded Answer')).toBeInTheDocument()
    expect(screen.getByText('INR 760,000.00')).toBeInTheDocument()
    expect(screen.getByText('GrantTrace Summary v2')).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'View public profile' })).toHaveAttribute(
      'href',
      '/ngos/11111111-1111-4111-8111-111111111101'
    )

    fireEvent.click(screen.getByRole('button', { name: 'New conversation' }))
    await waitFor(() => expect(clearSpy).toHaveBeenCalledWith('conv_test123'))
  })

  it('renders ambiguous NGO clarification choices and safe error recovery', async () => {
    vi.spyOn(askjanvishwasApi, 'askPublic')
      .mockResolvedValueOnce({
        data: {
          ...MOCK_GCW_ANSWER,
          status: 'insufficient_evidence',
          answerability_status: 'ambiguous',
          answer: 'Multiple published NGOs match your query. Please select the specific organization below.',
          resolved_public_organization: null,
          clarification_choices: [
            MOCK_GCW_ANSWER.resolved_public_organization!,
            {
              ...MOCK_GCW_ANSWER.resolved_public_organization!,
              organization_id: '11111111-1111-4111-8111-111111111102',
              public_name: 'Gramin Seva Foundation',
              public_district: 'Nashik',
            },
          ],
          citations: [],
          sources: [],
          financial_facts: [],
        },
        request_id: 'req-amb',
      })

    render(
      <MemoryRouter>
        <AskJanvishwasPage />
      </MemoryRouter>
    )

    fireEvent.change(screen.getByLabelText('Ask a question about published NGO disclosures'), {
      target: { value: 'Total expenditure for Gramin Seva?' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Ask JANVISHWAS' }))

    await waitFor(() => {
      expect(screen.getByText('Clarification Needed')).toBeInTheDocument()
    })
    expect(screen.getByRole('button', { name: /Gramin Seva Foundation/ })).toBeInTheDocument()
  })

  it('handles HTTP 429 rate-limit response gracefully', async () => {
    vi.spyOn(askjanvishwasApi, 'askPublic').mockRejectedValueOnce({
      response: { status: 429 },
    })

    render(
      <MemoryRouter>
        <AskAssistantPanel />
      </MemoryRouter>
    )

    fireEvent.change(screen.getByLabelText('Ask a question about published NGO disclosures'), {
      target: { value: 'List published NGOs' },
    })
    fireEvent.click(screen.getByRole('button', { name: 'Ask JANVISHWAS' }))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/HTTP 429/)
    })
    expect(screen.getByRole('button', { name: 'Retry' })).toBeInTheDocument()
  })
})
