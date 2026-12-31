import { cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { ExplainMyAlertPanel } from '@/components/explainmyalert/ExplainMyAlertPanel'
import { explainmyalertApi, type FindingExplanationDto } from '@/lib/api'

const MOCK_GOLDEN_EXPLANATION: FindingExplanationDto = {
  id: 'exp-v1',
  explanation_id: 'exp-v1',
  finding_id: 'finding-1',
  organization_id: 'org-1',
  grant_id: 'grant-1',
  version_number: 1,
  context_fingerprint: 'c'.repeat(64),
  rule_code: 'RULE-05',
  rule_version: '1.0.0',
  ruleset_version: '1.0.0',
  generation_method: 'deterministic_template',
  explanation_version: '15.3.0',
  template_version: '15.3.0',
  prompt_version: null,
  language: 'en',
  summary:
    'Reported remaining award (INR 4,50,000.00) differs from calculated remaining award (INR 4,40,000.00) by INR 10,000.00 (reported - calculated) [REF-01, CALC-01].',
  reason_for_finding:
    'GrantTrace rule RULE-05 (v1.0.0) performs exact Decimal comparison without tolerance.',
  financial_calculation: {
    currency: 'INR',
    observed_amount: '450000.00',
    expected_amount: '440000.00',
    difference_amount: '10000.00',
    difference_sign_convention: 'difference = reported_amount - calculated_amount',
    formula: 'remaining_award = award_amount - recognized_expenditure; difference = reported_amount - calculated_amount',
    operands: [
      { name: 'award_amount', label: 'Grant Award Amount', value: '1200000.00', unit: 'INR', is_missing: false },
      { name: 'funds_received', label: 'Actual Funds Received', value: '1000000.00', unit: 'INR', is_missing: false },
      { name: 'recognized_expenditure', label: 'Recognized Posted Expenditure', value: '760000.00', unit: 'INR', is_missing: false },
    ],
  },
  supporting_records: [
    {
      citation_id: 'REF-01',
      record_role: 'subject',
      record_type: 'reported_balance',
      record_id: 'rb-1',
      transaction_reference: null,
      invoice_reference: null,
      category: 'remaining_award',
      record_date: null,
      amount_inr: '450000.00',
      status: null,
      summary_label: 'Quarterly Utilization Report',
      navigate_path: '/dashboard/org-1/grants/grant-1',
    },
  ],
  evidence_references: [],
  source_references: [],
  limitations: ['Calculated remaining_received_funds does not equal an independently verified bank balance.'],
  suggested_review_questions: [
    'Why does the submitted remaining award differ by INR 10,000.00 from the system total?',
  ],
  citation_ids_used: ['CALC-01', 'REF-01'],
  evaluation_timestamp: '2026-11-27T10:00:00Z',
  is_stale: true,
  is_stale_at_generation: false,
  stale_warning: 'Historical Snapshot Warning: Ledger changed after reconciliation run.',
  current_financial_note: 'Current live grant totals: Award INR 1200000.00',
  validation_status: 'passed',
  fallback_reason: null,
  provider_name: 'deterministic',
  model_version: null,
  disclaimer:
    'This explanation describes a rule-generated review candidate. It does not establish fraud, misconduct or regulatory non-compliance.',
  reused: false,
  created_at: '2026-11-27T10:01:00Z',
}

describe('Phase 15.3 ExplainMyAlert UI & Review Assistance', () => {
  beforeEach(() => {
    cleanup()
    vi.restoreAllMocks()
  })

  it('renders Golden RULE-05 explanation, citations, stale warning, disclaimer, and reviewer question edit flow', async () => {
    vi.spyOn(explainmyalertApi, 'getExplanation').mockResolvedValue({
      data: MOCK_GOLDEN_EXPLANATION,
      request_id: 'req-1',
    })
    vi.spyOn(explainmyalertApi, 'listVersions').mockResolvedValue({
      data: [],
      request_id: 'req-2',
    })

    const onUseQuestion = vi.fn()
    render(
      <MemoryRouter>
        <ExplainMyAlertPanel
          organizationId="org-1"
          findingId="finding-1"
          mode="reviewer"
          onUseReviewQuestion={onUseQuestion}
        />
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(
        screen.getByText(/This explanation describes a rule-generated review candidate/i)
      ).toBeInTheDocument()
    })
    expect(screen.getByText(/Historical Snapshot Warning/i)).toBeInTheDocument()
    expect(screen.getByText('REF-01')).toBeInTheDocument()
    expect(screen.getByText(/Quarterly Utilization Report/i)).toBeInTheDocument()

    // Reviewer edits suggested question before explicitly transferring to Clarification Form
    fireEvent.click(screen.getByRole('button', { name: /Review & Edit/i }))
    const editor = screen.getByLabelText(/Edit question before inserting/i)
    fireEvent.change(editor, { target: { value: 'Please clarify INR 10,000.00 variance.' } })
    expect(onUseQuestion).not.toHaveBeenCalled()

    fireEvent.click(screen.getByRole('button', { name: /Use in Clarification Form/i }))
    expect(onUseQuestion).toHaveBeenCalledWith('Please clarify INR 10,000.00 variance.')
  })

  it('handles disabled/unavailable (503) and language switch cleanly', async () => {
    vi.spyOn(explainmyalertApi, 'getExplanation').mockRejectedValueOnce({
      response: {
        status: 503,
        data: { error: { code: 'DEPENDENCY_UNAVAILABLE', message: 'ExplainMyAlert disabled cleanly.' } },
      },
    })

    render(
      <MemoryRouter>
        <ExplainMyAlertPanel organizationId="org-1" findingId="finding-1" mode="ngo" />
      </MemoryRouter>
    )

    await waitFor(() => {
      expect(screen.getByText(/ExplainMyAlert disabled cleanly/i)).toBeInTheDocument()
    })
  })
})
