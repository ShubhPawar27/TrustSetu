import { useEffect, useState } from 'react'
import {
  explainmyalertApi,
  type ExplainLanguage,
  type ExplanationVersionMetaDto,
  type FindingExplanationDto,
} from '@/lib/api'
import { Alert } from '@/components/Alert'
import { Button } from '@/components/Button'
import { Card } from '@/components/Card'
import { ErrorPanel } from '@/components/ErrorPanel'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import {
  EvidenceCitationList,
  ExplanationLimitations,
  ExplanationMethodLabel,
  FindingReasonSummary,
  FinancialCalculationCard,
  HistoricalContextWarning,
  SuggestedReviewQuestions,
} from '@/components/explainmyalert/ExplainMyAlertParts'

export interface ExplainMyAlertPanelProps {
  organizationId: string
  findingId: string
  mode?: 'ngo' | 'reviewer'
  onUseReviewQuestion?: (question: string) => void
}

export function ExplainMyAlertPanel({
  organizationId,
  findingId,
  mode = 'ngo',
  onUseReviewQuestion,
}: ExplainMyAlertPanelProps) {
  const [explanation, setExplanation] = useState<FindingExplanationDto | null>(null)
  const [versions, setVersions] = useState<ExplanationVersionMetaDto[]>([])
  const [language, setLanguage] = useState<ExplainLanguage>('en')
  const [loading, setLoading] = useState<boolean>(true)
  const [regenerating, setRegenerating] = useState<boolean>(false)
  const [unavailableMsg, setUnavailableMsg] = useState<string | null>(null)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)

  async function loadExplanation(targetLang: ExplainLanguage = language) {
    setLoading(true)
    setUnavailableMsg(null)
    setErrorMsg(null)
    try {
      const res = await explainmyalertApi.getExplanation(organizationId, findingId, targetLang)
      setExplanation(res.data)
      try {
        const verRes = await explainmyalertApi.listVersions(organizationId, findingId)
        setVersions(verRes.data)
      } catch {
        setVersions([])
      }
    } catch (err: unknown) {
      const resp = (err as { response?: { status?: number; data?: { error?: { code?: string; message?: string } } } })?.response
      const status = resp?.status
      const msg = resp?.data?.error?.message
      if (status === 503) {
        setUnavailableMsg(
          msg || 'ExplainMyAlert service is currently disabled. Rule details remain accessible below.'
        )
      } else if (status === 403 || status === 404) {
        setErrorMsg(msg || 'You do not have permission to view this explanation.')
      } else {
        setErrorMsg(msg || 'Unable to load ExplainMyAlert explanation.')
      }
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (organizationId && findingId) {
      void loadExplanation(language)
    }
  }, [organizationId, findingId, language])

  async function handleRegenerate() {
    setRegenerating(true)
    setErrorMsg(null)
    try {
      const res = await explainmyalertApi.generateExplanation(organizationId, findingId, {
        language,
        force_regenerate: true,
        use_optional_llm: false,
      })
      setExplanation(res.data)
      const verRes = await explainmyalertApi.listVersions(organizationId, findingId)
      setVersions(verRes.data)
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response?.data
        ?.error?.message
      setErrorMsg(msg || 'Failed to regenerate explanation version.')
    } finally {
      setRegenerating(false)
    }
  }

  return (
    <Card
      title="ExplainMyAlert — Evidence-Grounded Explanation"
      subtitle="Deterministic calculation breakdown, validated supporting citations, and review guidance"
    >
      {loading ? (
        <div className="space-y-3">
          <LoadingSkeleton className="h-8 w-72" />
          <LoadingSkeleton className="h-24" />
        </div>
      ) : unavailableMsg ? (
        <Alert variant="info" message={unavailableMsg} />
      ) : errorMsg ? (
        <div className="space-y-2">
          <ErrorPanel message={errorMsg} />
          <Button size="sm" variant="secondary" onClick={() => void loadExplanation(language)}>
            Retry
          </Button>
        </div>
      ) : !explanation ? (
        <Alert variant="info" message="No explanation generated yet." />
      ) : (
        <div className="space-y-4">
          {/* Mandatory calm neutral notice */}
          <Alert
            variant="info"
            message={explanation.disclaimer}
          />

          {/* Top provenance bar: method label, language switch, regenerate */}
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-border-default pb-3">
            <ExplanationMethodLabel
              generationMethod={explanation.generation_method}
              templateVersion={explanation.template_version}
              versionNumber={explanation.version_number}
              fallbackReason={explanation.fallback_reason}
            />
            <div className="flex flex-wrap items-center gap-2">
              <label className="text-xs text-text-muted" htmlFor="ema-lang-select">
                Language:
              </label>
              <select
                id="ema-lang-select"
                className="rounded border border-border-default bg-white px-2 py-1 text-xs text-text-primary"
                value={language}
                onChange={(e) => setLanguage(e.target.value as ExplainLanguage)}
              >
                <option value="en">English (Baseline)</option>
                <option value="hi">Hindi (हिन्दी)</option>
                <option value="mr">Marathi (मराठी)</option>
              </select>
              <Button
                size="sm"
                variant="secondary"
                disabled={regenerating}
                onClick={() => void handleRegenerate()}
              >
                {regenerating ? 'Regenerating...' : 'New Version Snapshot'}
              </Button>
            </div>
          </div>

          <HistoricalContextWarning
            isStale={explanation.is_stale}
            staleWarning={explanation.stale_warning}
            currentFinancialNote={explanation.current_financial_note}
          />

          <FindingReasonSummary
            summary={explanation.summary}
            reasonForFinding={explanation.reason_for_finding}
            ruleCode={explanation.rule_code}
            ruleVersion={explanation.rule_version}
            rulesetVersion={explanation.ruleset_version}
          />

          <FinancialCalculationCard calculation={explanation.financial_calculation} />

          <EvidenceCitationList
            supportingRecords={explanation.supporting_records}
            evidenceReferences={explanation.evidence_references}
            sourceReferences={explanation.source_references}
          />

          <ExplanationLimitations limitations={explanation.limitations} />

          <SuggestedReviewQuestions
            questions={explanation.suggested_review_questions}
            onUseQuestion={mode === 'reviewer' ? onUseReviewQuestion : undefined}
          />

          {versions.length > 0 && (
            <p className="text-[11px] text-text-muted">
              Immutable explanation history: {versions.length} version(s) recorded · Context fingerprint{' '}
              <code>{explanation.context_fingerprint.slice(0, 12)}…</code>
            </p>
          )}
        </div>
      )}
    </Card>
  )
}
