import { useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import {
  askjanvishwasApi,
  type AskAnswerDto,
  type AskLanguage,
  type PublicOrganizationChoiceDto,
} from '@/lib/api'
import { SourceStatusLabel } from '@/features/janvishwas/components/SourceStatusLabel'

interface ChatTurn {
  id: string
  question: string
  response?: AskAnswerDto
  errorMessage?: string
}

interface AskAssistantPanelProps {
  organizationId?: string
  organizationName?: string
  initialQuestion?: string
}

const LANGUAGE_LABELS: Array<{ code: AskLanguage; label: string }> = [
  { code: 'en', label: 'English' },
  { code: 'hi', label: 'हिन्दी' },
  { code: 'mr', label: 'मराठी' },
]

function statusBadgeStyle(status: AskAnswerDto['answerability_status']): string {
  switch (status) {
    case 'answered':
      return 'bg-emerald-50 text-emerald-800 border-emerald-200'
    case 'ambiguous':
      return 'bg-amber-50 text-amber-800 border-amber-200'
    case 'unsupported':
      return 'bg-rose-50 text-rose-800 border-rose-200'
    default:
      return 'bg-slate-100 text-slate-700 border-slate-300'
  }
}

function statusHeading(status: AskAnswerDto['answerability_status']): string {
  switch (status) {
    case 'answered':
      return 'Grounded Answer'
    case 'ambiguous':
      return 'Clarification Needed'
    case 'unsupported':
      return 'Outside Public Scope'
    case 'temporarily_unavailable':
      return 'Snapshot Unavailable'
    default:
      return 'Not Disclosed'
  }
}

export function AskAssistantPanel({
  organizationId,
  organizationName,
  initialQuestion = '',
}: AskAssistantPanelProps) {
  const [questionInput, setQuestionInput] = useState(initialQuestion)
  const [language, setLanguage] = useState<AskLanguage>('en')
  const [conversationId, setConversationId] = useState<string | undefined>(undefined)
  const [turns, setTurns] = useState<ChatTurn[]>([])
  const [loading, setLoading] = useState(false)
  const [lastFailedQuestion, setLastFailedQuestion] = useState<string | null>(null)

  const samplePrompts = organizationName
    ? [
        `What is the total expenditure reported by ${organizationName}?`,
        `How much grant award and funds received did ${organizationName} disclose?`,
        `Break down expenditure categories for ${organizationName}`,
        `What are the FCRA and registration disclosures for ${organizationName}?`,
      ]
    : [
        'What is the total expenditure and funds received by Community Water Access Initiative?',
        'List currently published NGOs on JANVISHWAS',
        'Show registration and FCRA disclosures for Golden Community Water',
        'How much funding was disclosed in Maharashtra?',
      ]

  async function submitQuestion(rawText: string, overrideOrgId?: string) {
    const trimmed = rawText.trim()
    if (trimmed.length < 2 || loading) return

    setLoading(true)
    setLastFailedQuestion(null)
    const turnId = `turn-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`
    const effectiveOrg = overrideOrgId || organizationId

    try {
      const apiRes = effectiveOrg
        ? await askjanvishwasApi.askNgo(effectiveOrg, {
            question: trimmed,
            conversation_id: conversationId,
            language,
          })
        : await askjanvishwasApi.askPublic({
            question: trimmed,
            conversation_id: conversationId,
            language,
          })

      const data = apiRes.data
      if (data.conversation_id) {
        setConversationId(data.conversation_id)
      }
      setTurns((prev) => [...prev, { id: turnId, question: trimmed, response: data }])
      setQuestionInput('')
    } catch (err: any) {
      const status = err?.response?.status
      const serverMsg = err?.response?.data?.error?.message
      let msg =
        serverMsg ||
        'Unable to reach AskJANVISHWAS right now. Please try again in a moment.'
      if (status === 429) {
        msg =
          'Public assistant request limit reached (HTTP 429). Please pause briefly before asking another question.'
      } else if (status === 404) {
        msg =
          'No active published public disclosure is currently available for this organization (it may be unpublished or retracted).'
      } else if (status === 503) {
        msg =
          'AskJANVISHWAS is currently disabled pending governance approval in this environment.'
      }
      setLastFailedQuestion(trimmed)
      setTurns((prev) => [...prev, { id: turnId, question: trimmed, errorMessage: msg }])
    } finally {
      setLoading(false)
    }
  }

  function handleFormSubmit(e: FormEvent) {
    e.preventDefault()
    void submitQuestion(questionInput)
  }

  async function handleNewConversation() {
    if (conversationId) {
      try {
        await askjanvishwasApi.clearConversation(conversationId)
      } catch {
        // Best-effort server cleanup
      }
    }
    setConversationId(undefined)
    setTurns([])
    setLastFailedQuestion(null)
  }

  function handleClarifyOrg(choice: PublicOrganizationChoiceDto, originalQuery: string) {
    void submitQuestion(`${originalQuery}`, choice.organization_id)
  }

  return (
    <div
      className="rounded-lg border border-border-default bg-surface-card p-5 space-y-5"
      aria-label="AskJANVISHWAS Public Disclosure Assistant"
    >
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-border-default pb-4">
        <div className="space-y-1">
          <h3 className="text-h3 font-semibold text-text-primary">
            {organizationName
              ? `Ask JANVISHWAS about ${organizationName}`
              : 'Ask JANVISHWAS Public Information Assistant'}
          </h3>
          <p className="text-xs text-text-secondary">
            Answers strictly from current moderator-approved public disclosure snapshots with
            inline source citations. Never accesses private invoices, bank accounts, or drafts.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-md border border-border-default bg-surface-subtle p-0.5" role="group" aria-label="Response language">
            {LANGUAGE_LABELS.map((item) => (
              <button
                key={item.code}
                type="button"
                onClick={() => setLanguage(item.code)}
                className={`px-2.5 py-1 text-xs font-medium rounded transition-colors ${
                  language === item.code
                    ? 'bg-brand-primary text-white'
                    : 'text-text-secondary hover:text-text-primary'
                }`}
              >
                {item.label}
              </button>
            ))}
          </div>

          {turns.length > 0 && (
            <button
              type="button"
              onClick={() => void handleNewConversation()}
              className="px-3 py-1.5 text-xs font-medium rounded-md border border-border-default text-text-secondary hover:bg-surface-subtle"
            >
              New conversation
            </button>
          )}
        </div>
      </div>

      {/* Starter Prompt Chips */}
      {language !== 'en' && (
        <p className="text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-md px-3 py-2">
          Multilingual note: English is the primary verified baseline. Hindi and Marathi intent matching is supported with fallback to published English snapshot labels and exact INR figures.
        </p>
      )}
      <div className="space-y-2">
        <p className="text-xs font-medium text-text-muted">Suggested public questions</p>
        <div className="flex flex-wrap gap-2">
          {samplePrompts.map((prompt) => (
            <button
              key={prompt}
              type="button"
              disabled={loading}
              onClick={() => void submitQuestion(prompt)}
              className="text-left text-xs px-3 py-1.5 rounded-full border border-border-default bg-surface-subtle hover:border-brand-primary hover:text-brand-primary transition-colors disabled:opacity-50"
            >
              {prompt}
            </button>
          ))}
        </div>
      </div>

      {/* Conversation History */}
      {turns.length > 0 && (
        <div className="space-y-4" aria-live="polite">
          {turns.map((turn) => {
            const resp = turn.response
            return (
              <div key={turn.id} className="space-y-3 rounded-lg border border-border-default bg-surface-subtle/40 p-4">
                <div className="text-sm font-medium text-text-primary">
                  <span className="text-xs uppercase tracking-wide text-text-muted mr-2">Question:</span>
                  {turn.question}
                </div>

                {turn.errorMessage && (
                  <div
                    role="alert"
                    className="rounded-md border border-rose-200 bg-rose-50 p-3 text-xs text-rose-800 flex flex-wrap items-center justify-between gap-2"
                  >
                    <span>{turn.errorMessage}</span>
                    {lastFailedQuestion === turn.question && (
                      <button
                        type="button"
                        onClick={() => void submitQuestion(turn.question)}
                        className="px-2.5 py-1 rounded border border-rose-300 bg-white font-medium hover:bg-rose-100"
                      >
                        Retry
                      </button>
                    )}
                  </div>
                )}

                {resp && (
                  <div className="space-y-3 rounded-md border border-border-default bg-surface-card p-4">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span
                        className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium border ${statusBadgeStyle(
                          resp.answerability_status
                        )}`}
                      >
                        {statusHeading(resp.answerability_status)}
                      </span>

                      <div className="flex flex-wrap items-center gap-2 text-xs text-text-muted">
                        {resp.resolved_public_organization && (
                          <Link
                            to={`/ngos/${resp.resolved_public_organization.organization_id}`}
                            className="font-medium text-brand-primary hover:underline"
                          >
                            {resp.resolved_public_organization.public_name} (v
                            {resp.resolved_public_organization.snapshot_version})
                          </Link>
                        )}
                        {resp.reporting_period?.label && (
                          <span>Period: {resp.reporting_period.label}</span>
                        )}
                        {resp.published_at && (
                          <span>Published: {resp.published_at.slice(0, 10)}</span>
                        )}
                      </div>
                    </div>

                    <p className="text-sm text-text-primary whitespace-pre-line leading-relaxed">
                      {resp.answer}
                    </p>

                    {/* Ambiguous NGO Disambiguation Choices */}
                    {resp.clarification_choices && resp.clarification_choices.length > 0 && (
                      <div className="space-y-1.5 pt-1">
                        <p className="text-xs font-medium text-text-secondary">
                          Select a specific published NGO:
                        </p>
                        <div className="flex flex-wrap gap-2">
                          {resp.clarification_choices.map((choice) => (
                            <button
                              key={choice.organization_id}
                              type="button"
                              disabled={loading}
                              onClick={() => handleClarifyOrg(choice, turn.question)}
                              className="px-3 py-1.5 text-xs font-medium rounded-md border border-brand-primary/40 bg-brand-soft text-brand-primary hover:bg-brand-primary hover:text-white transition-colors"
                            >
                              {choice.public_name} ({choice.public_district}, {choice.public_state})
                            </button>
                          ))}
                        </div>
                      </div>
                    )}

                    {/* Grounded Financial Facts */}
                    {resp.financial_facts && resp.financial_facts.length > 0 && (
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 pt-2 border-t border-border-default">
                        {resp.financial_facts.slice(0, 4).map((fact) => (
                          <div
                            key={`${fact.citation_id}-${fact.label}`}
                            className="rounded border border-border-default bg-surface-subtle/50 p-2.5 text-xs space-y-1"
                          >
                            <div className="flex items-center justify-between gap-2">
                              <span className="font-medium text-text-primary">{fact.label}</span>
                              <span className="font-mono text-[11px] text-text-muted">
                                [{fact.citation_id}]
                              </span>
                            </div>
                            <p className="text-sm font-semibold text-text-primary">
                              {fact.amount_inr || fact.text_value || 'Not available'}
                            </p>
                            <div className="flex items-center justify-between gap-2 text-[11px] text-text-muted">
                              <SourceStatusLabel status={fact.source_status} />
                              <span>{fact.source_date ? fact.source_date.slice(0, 10) : ''}</span>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}

                    {/* Citations */}
                    {resp.citations && resp.citations.length > 0 && (
                      <div className="pt-2 border-t border-border-default space-y-1">
                        <p className="text-xs font-medium text-text-secondary">
                          Public Disclosure Sources
                        </p>
                        <ul className="space-y-1 text-xs text-text-muted">
                          {resp.citations.slice(0, 5).map((cit) => (
                            <li key={cit.citation_id} className="flex flex-wrap items-center gap-2">
                              <span className="font-mono font-semibold text-text-primary">
                                [{cit.citation_id}]
                              </span>
                              <span>{cit.source_name}</span>
                              <SourceStatusLabel status={cit.source_status} />
                              <span>Snapshot v{cit.snapshot_version}</span>
                              <Link to={cit.profile_path} className="text-link hover:underline">
                                View public profile
                              </Link>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}

                    {/* Limitations & Disclaimer */}
                    {resp.limitations && resp.limitations.length > 0 && (
                      <div className="rounded bg-amber-50/70 border border-amber-200 px-3 py-2 text-xs text-amber-900 space-y-0.5">
                        {resp.limitations.map((lim, i) => (
                          <p key={i}>{lim}</p>
                        ))}
                      </div>
                    )}

                    {/* Suggested Follow-Ups */}
                    {resp.suggested_follow_up_questions &&
                      resp.suggested_follow_up_questions.length > 0 && (
                        <div className="flex flex-wrap gap-1.5 pt-1">
                          {resp.suggested_follow_up_questions.map((fq) => (
                            <button
                              key={fq}
                              type="button"
                              disabled={loading}
                              onClick={() =>
                                void submitQuestion(
                                  fq,
                                  resp.resolved_public_organization?.organization_id
                                )
                              }
                              className="text-[11px] px-2.5 py-1 rounded border border-border-default hover:border-brand-primary text-text-secondary hover:text-brand-primary"
                            >
                              {fq}
                            </button>
                          ))}
                        </div>
                      )}

                    <p className="text-[11px] text-text-muted pt-1 border-t border-border-default">
                      {resp.disclaimer}
                    </p>
                  </div>
                )}
              </div>
            )
          })}
        </div>
      )}

      {loading && (
        <div role="status" className="text-xs text-text-secondary flex items-center gap-2">
          <span className="inline-block h-2 w-2 rounded-full bg-brand-primary animate-pulse" />
          Checking current published public disclosures...
        </div>
      )}

      <form onSubmit={handleFormSubmit} className="flex flex-col sm:flex-row gap-2">
        <label htmlFor="ask-janvishwas-input" className="sr-only">
          Ask a question about published NGO disclosures
        </label>
        <input
          id="ask-janvishwas-input"
          type="text"
          value={questionInput}
          onChange={(e) => setQuestionInput(e.target.value)}
          maxLength={500}
          placeholder={
            organizationName
              ? `Ask about ${organizationName}'s published grants, expenditure, projects, or FCRA...`
              : 'Ask about any published NGO (e.g., total expenditure for Community Water)...'
          }
          className="flex-1 rounded-md border border-border-default bg-surface-card px-3 py-2 text-sm text-text-primary focus:border-brand-primary focus:outline-none"
        />
        <button
          type="submit"
          disabled={loading || questionInput.trim().length < 2}
          className="px-4 py-2 rounded-md bg-brand-primary text-white text-sm font-medium hover:bg-brand-hover disabled:opacity-50"
        >
          Ask JANVISHWAS
        </button>
      </form>
    </div>
  )
}
