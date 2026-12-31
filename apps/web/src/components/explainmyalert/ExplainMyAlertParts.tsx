import { useState } from 'react'
import { Link } from 'react-router-dom'
import type {
  ExplanationEvidenceCitationDto,
  ExplanationSourceCitationDto,
  ExplanationSupportingRecordDto,
  FinancialCalculationBreakdownDto,
} from '@/lib/api'
import { formatINR } from '@/lib/permissions'
import { Alert } from '@/components/Alert'
import { Badge } from '@/components/Badge'
import { Button } from '@/components/Button'
import { FinancialMetricTile } from '@/components/FinancialMetricTile'

export function ExplanationMethodLabel({
  generationMethod,
  templateVersion,
  versionNumber,
  fallbackReason,
}: {
  generationMethod: string
  templateVersion: string
  versionNumber: number
  fallbackReason: string | null
}) {
  const isFallback = generationMethod === 'deterministic_fallback'
  const label =
    generationMethod === 'llm_enhanced_grounded'
      ? `Grounded Model Assist · v${versionNumber}`
      : isFallback
      ? `Deterministic Fallback · v${versionNumber}`
      : `Deterministic Template (T-${templateVersion}) · v${versionNumber}`

  return (
    <div className="flex flex-wrap items-center gap-2">
      <Badge label={label} variant={isFallback ? 'warning' : 'info'} />
      {fallbackReason && (
        <span className="text-xs text-text-muted">Fallback reason: {fallbackReason}</span>
      )}
    </div>
  )
}

export function HistoricalContextWarning({
  isStale,
  staleWarning,
  currentFinancialNote,
}: {
  isStale: boolean
  staleWarning: string | null
  currentFinancialNote: string | null
}) {
  if (!isStale && !currentFinancialNote) return null
  return (
    <div className="space-y-2">
      {isStale && (
        <Alert
          variant="warning"
          message={
            staleWarning ||
            'Historical Snapshot Warning: Grant ledger data changed after this reconciliation run. Historical calculation values are preserved.'
          }
        />
      )}
      {currentFinancialNote && (
        <p className="text-xs text-text-secondary bg-surface-subtle/60 border border-border-default rounded px-3 py-2">
          <strong>Current Live Context Note:</strong> {currentFinancialNote}
        </p>
      )}
    </div>
  )
}

export function FindingReasonSummary({
  summary,
  reasonForFinding,
  ruleCode,
  ruleVersion,
  rulesetVersion,
}: {
  summary: string
  reasonForFinding: string
  ruleCode: string
  ruleVersion: string
  rulesetVersion: string
}) {
  return (
    <div className="space-y-2 rounded-md border border-border-default bg-surface-card p-4">
      <div className="flex flex-wrap items-center gap-2">
        <Badge label={ruleCode} variant="info" />
        <Badge label={`Rule v${ruleVersion}`} variant="default" />
        <span className="text-xs text-text-muted">Ruleset {rulesetVersion}</span>
      </div>
      <p className="text-sm font-medium text-text-primary leading-relaxed">{summary}</p>
      <p className="text-xs text-text-secondary leading-relaxed">{reasonForFinding}</p>
    </div>
  )
}

export function FinancialCalculationCard({
  calculation,
}: {
  calculation: FinancialCalculationBreakdownDto
}) {
  const hasTopMetrics =
    calculation.observed_amount != null ||
    calculation.expected_amount != null ||
    calculation.difference_amount != null

  return (
    <div className="space-y-3 rounded-md border border-border-default bg-surface-subtle/30 p-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold text-text-primary">Authoritative Financial Calculation</h3>
        <span className="text-xs text-text-muted font-mono">{calculation.currency}</span>
      </div>

      {hasTopMetrics && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <FinancialMetricTile
            label="Observed / Reported"
            amount={calculation.observed_amount}
            subtitle={calculation.observed_amount != null ? 'At evaluation time' : 'Not applicable'}
          />
          <FinancialMetricTile
            label="Expected / Calculated"
            amount={calculation.expected_amount}
            subtitle={calculation.expected_amount != null ? 'Deterministic baseline' : 'Not applicable'}
            emphasis="info"
          />
          <FinancialMetricTile
            label="Difference"
            amount={calculation.difference_amount}
            subtitle={calculation.difference_sign_convention || 'Variance'}
            emphasis="warning"
          />
        </div>
      )}

      <p className="text-xs text-text-muted">
        <strong>Formula:</strong> <code>{calculation.formula}</code>
      </p>

      {calculation.operands.length > 0 && (
        <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2 text-xs">
          {calculation.operands.map((op) => (
            <div key={op.name} className="rounded border border-border-default bg-white px-3 py-2">
              <dt className="text-text-muted font-medium">{op.label}</dt>
              <dd className="font-semibold text-text-primary mt-0.5">
                {op.is_missing || op.value == null
                  ? 'Unavailable'
                  : op.unit === 'INR'
                  ? formatINR(op.value)
                  : op.value}
              </dd>
            </div>
          ))}
        </dl>
      )}
    </div>
  )
}

export function EvidenceCitationList({
  supportingRecords,
  evidenceReferences,
  sourceReferences,
}: {
  supportingRecords: ExplanationSupportingRecordDto[]
  evidenceReferences: ExplanationEvidenceCitationDto[]
  sourceReferences: ExplanationSourceCitationDto[]
}) {
  return (
    <div className="space-y-3 rounded-md border border-border-default p-4">
      <h3 className="text-sm font-semibold text-text-primary">
        Validated Citations & Supporting Records
      </h3>

      {supportingRecords.length === 0 && evidenceReferences.length === 0 && sourceReferences.length === 0 ? (
        <p className="text-xs text-text-muted">
          No individual supporting records attached (calculation-level anchor [CALC-01] only).
        </p>
      ) : (
        <ul className="space-y-2 text-xs">
          {supportingRecords.map((rec) => (
            <li
              key={rec.citation_id}
              className="flex flex-wrap items-center justify-between gap-2 rounded border border-border-default bg-surface-subtle/30 px-3 py-2"
            >
              <div>
                <Badge label={rec.citation_id} variant="info" />{' '}
                <span className="font-medium text-text-primary">{rec.summary_label || rec.record_id}</span>
                <span className="text-text-muted ml-2">
                  ({rec.record_type.replace(/_/g, ' ')} · {rec.record_role})
                </span>
                {rec.record_date && <span className="text-text-muted ml-2">· {rec.record_date}</span>}
              </div>
              <div className="flex items-center gap-3">
                {rec.amount_inr != null && (
                  <span className="font-semibold text-text-primary">{formatINR(rec.amount_inr)}</span>
                )}
                {rec.navigate_path && (
                  <Link to={rec.navigate_path} className="text-link hover:underline">
                    Inspect record →
                  </Link>
                )}
              </div>
            </li>
          ))}

          {evidenceReferences.map((ev) => (
            <li
              key={ev.citation_id}
              className="flex flex-wrap items-center justify-between gap-2 rounded border border-border-default bg-surface-subtle/30 px-3 py-2"
            >
              <div>
                <Badge label={ev.citation_id} variant="default" />{' '}
                <span className="font-medium text-text-primary">
                  {ev.document_title || ev.original_filename || ev.document_version_id}
                </span>
                {ev.version_number != null && (
                  <span className="text-text-muted ml-1">(v{ev.version_number})</span>
                )}
                <span className="text-text-muted ml-2">
                  · Status: {ev.processing_status || 'unknown'}
                </span>
                {ev.proofextract_state && ev.proofextract_state !== 'not_run' && (
                  <span className="text-text-muted ml-2">
                    · ProofExtract: {ev.proofextract_state.replace(/_/g, ' ')}
                  </span>
                )}
              </div>
              {ev.sha256_prefix && (
                <code className="text-[11px] text-text-muted">SHA {ev.sha256_prefix}…</code>
              )}
            </li>
          ))}

          {sourceReferences.map((src) => (
            <li
              key={src.citation_id}
              className="flex flex-wrap items-center justify-between gap-2 rounded border border-border-default bg-surface-subtle/30 px-3 py-2"
            >
              <div>
                <Badge label={src.citation_id} variant="default" />{' '}
                <span className="font-medium text-text-primary">{src.source_name}</span>
                <span className="text-text-muted ml-2">
                  ({src.source_type} · {src.source_status})
                </span>
              </div>
              {src.observation_date && (
                <span className="text-text-muted">Observed {src.observation_date}</span>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}

export function ExplanationLimitations({ limitations }: { limitations: string[] }) {
  if (limitations.length === 0) return null
  return (
    <div className="rounded-md border border-border-default bg-surface-subtle/30 p-4 space-y-1.5">
      <h3 className="text-xs font-semibold text-text-muted uppercase tracking-wide">
        Known Limitations & Uncertainty
      </h3>
      <ul className="list-disc pl-5 space-y-1 text-xs text-text-secondary">
        {limitations.map((lim, i) => (
          <li key={i}>{lim}</li>
        ))}
      </ul>
    </div>
  )
}

export function SuggestedReviewQuestions({
  questions,
  onUseQuestion,
}: {
  questions: string[]
  onUseQuestion?: (question: string) => void
}) {
  const [editedText, setEditedText] = useState<string>('')
  const [selectedIdx, setSelectedIdx] = useState<number | null>(null)

  if (questions.length === 0) return null

  return (
    <div className="rounded-md border border-border-default p-4 space-y-3">
      <div>
        <h3 className="text-sm font-semibold text-text-primary">
          Suggested Human Review & Clarification Questions
        </h3>
        <p className="text-xs text-text-muted">
          Advisory prompts only — reviewers may inspect, edit, and explicitly submit via the clarification form.
        </p>
      </div>

      <ul className="space-y-2">
        {questions.map((q, idx) => (
          <li
            key={idx}
            className="flex flex-wrap items-start justify-between gap-2 rounded border border-border-default bg-surface-subtle/20 p-2.5 text-xs"
          >
            <span className="text-text-primary flex-1">{q}</span>
            {onUseQuestion && (
              <Button
                size="sm"
                variant="secondary"
                onClick={() => {
                  setSelectedIdx(idx)
                  setEditedText(q)
                }}
              >
                Review & Edit
              </Button>
            )}
          </li>
        ))}
      </ul>

      {onUseQuestion && selectedIdx !== null && (
        <div className="space-y-2 border-t border-border-default pt-3">
          <label className="block text-xs font-medium text-text-primary" htmlFor="ema-edit-question">
            Edit question before inserting into Clarification Form
          </label>
          <textarea
            id="ema-edit-question"
            rows={3}
            className="w-full rounded border border-border-default bg-white p-2 text-xs text-text-primary"
            value={editedText}
            onChange={(e) => setEditedText(e.target.value)}
          />
          <div className="flex items-center gap-2">
            <Button
              size="sm"
              variant="primary"
              disabled={!editedText.trim()}
              onClick={() => {
                onUseQuestion(editedText.trim())
                setSelectedIdx(null)
              }}
            >
              Use in Clarification Form
            </Button>
            <Button size="sm" variant="secondary" onClick={() => setSelectedIdx(null)}>
              Cancel
            </Button>
          </div>
        </div>
      )}
    </div>
  )
}
