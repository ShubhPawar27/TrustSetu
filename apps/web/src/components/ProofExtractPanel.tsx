import { useEffect, useState, type FormEvent } from 'react'
import { Link } from 'react-router-dom'
import {
  grantsApi,
  projectsApi,
  proofextractApi,
  type DocumentExtractionDto,
  type DocumentVersionDto,
  type GrantDto,
  type ProjectDto,
} from '@/lib/api'
import { Alert } from '@/components/Alert'
import { Badge } from '@/components/Badge'
import { Button } from '@/components/Button'
import { Card } from '@/components/Card'
import { Input, Select } from '@/components/FormField'
import { Modal } from '@/components/Modal'

interface ProofExtractPanelProps {
  orgId: string
  documentId: string
  version: DocumentVersionDto
  canEdit: boolean
  basePath: string
}

function statusBadgeVariant(
  status: string
): 'default' | 'success' | 'warning' | 'danger' | 'info' {
  switch (status) {
    case 'confirmed':
    case 'suggested':
      return 'success'
    case 'needs_manual_review':
      return 'warning'
    case 'failed':
    case 'rejected':
    case 'unsupported_document':
      return 'danger'
    default:
      return 'info'
  }
}

export function ProofExtractPanel({
  orgId,
  documentId,
  version,
  canEdit,
  basePath,
}: ProofExtractPanelProps) {
  const [history, setHistory] = useState<DocumentExtractionDto[]>([])
  const [active, setActive] = useState<DocumentExtractionDto | null>(null)
  const [loading, setLoading] = useState(false)
  const [running, setRunning] = useState(false)
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const [infoMsg, setInfoMsg] = useState<string | null>(null)
  const [showRawText, setShowRawText] = useState(false)

  // Field-level human edits
  const [fieldEdits, setFieldEdits] = useState<
    Record<string, { action: 'accept' | 'correct' | 'reject' | 'mark_unavailable'; value: string }>
  >({})
  const [reviewSaving, setReviewSaving] = useState(false)
  const [confirmModalOpen, setConfirmModalOpen] = useState(false)
  const [reviewRationale, setReviewRationale] = useState('')

  // Draft expenditure prefill modal (ALWAYS creates status='draft')
  const [draftModalOpen, setDraftModalOpen] = useState(false)
  const [grants, setGrants] = useState<GrantDto[]>([])
  const [projects, setProjects] = useState<ProjectDto[]>([])
  const [draftSaving, setDraftSaving] = useState(false)
  const [draftForm, setDraftForm] = useState({
    grant_id: '',
    project_id: '',
    transaction_reference: '',
    invoice_reference: '',
    expense_date: new Date().toISOString().slice(0, 10),
    category: 'Equipment',
    amount: '',
    description: '',
  })

  const syncEditsFromExtraction = (ext: DocumentExtractionDto) => {
    const next: Record<
      string,
      { action: 'accept' | 'correct' | 'reject' | 'mark_unavailable'; value: string }
    > = {}
    for (const f of ext.extracted_fields) {
      const reviewed = ext.reviewed_fields?.[f.field_name]
      if (reviewed) {
        next[f.field_name] = {
          action: reviewed.action as 'accept' | 'correct' | 'reject' | 'mark_unavailable',
          value: reviewed.value ?? '',
        }
      } else {
        next[f.field_name] = {
          action: f.normalized_value ? 'accept' : 'mark_unavailable',
          value: f.normalized_value ?? '',
        }
      }
    }
    setFieldEdits(next)
  }

  const loadHistory = async () => {
    setLoading(true)
    setErrorMsg(null)
    try {
      const res = await proofextractApi.listByVersion(orgId, documentId, version.id)
      setHistory(res.data)
      if (res.data.length > 0) {
        const detail = await proofextractApi.getDetail(orgId, res.data[0].id)
        setActive(detail.data)
        syncEditsFromExtraction(detail.data)
      } else {
        setActive(null)
      }
    } catch {
      setErrorMsg('Unable to load ProofExtract history for this document version.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadHistory()
  }, [orgId, documentId, version.id])

  const handleRunExtraction = async () => {
    setRunning(true)
    setErrorMsg(null)
    setInfoMsg(null)
    try {
      const res = await proofextractApi.initiate(orgId, documentId, version.id, {
        preprocess_profile: 'contrast_deskew',
      })
      const detail = await proofextractApi.getDetail(orgId, res.data.id)
      setActive(detail.data)
      syncEditsFromExtraction(detail.data)
      setInfoMsg(
        res.data.reused
          ? 'Loaded prior ProofExtract suggestion run for this document checksum.'
          : 'AI-assisted ProofExtract suggestions generated. Please review carefully before confirming.'
      )
      await loadHistory()
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setErrorMsg(
        apiErr ||
          'ProofExtract is unavailable or disabled in this environment. Standard manual entry remains active.'
      )
    } finally {
      setRunning(false)
    }
  }

  const handleSubmitReview = async (decision: 'save_edits' | 'confirm' | 'reject_extraction') => {
    if (!active) return
    setReviewSaving(true)
    setErrorMsg(null)
    try {
      const actions = Object.entries(fieldEdits).map(([field_name, state]) => ({
        field_name,
        action: state.action,
        corrected_value: state.action === 'correct' ? state.value : undefined,
      }))
      const res = await proofextractApi.review(orgId, active.id, {
        decision,
        field_actions: actions,
        rationale: reviewRationale.trim() || undefined,
      })
      setActive(res.data)
      syncEditsFromExtraction(res.data)
      setConfirmModalOpen(false)
      setInfoMsg(
        decision === 'confirm'
          ? 'Extraction suggestions confirmed. Original model outputs remain preserved.'
          : decision === 'reject_extraction'
          ? 'Extraction suggestions rejected.'
          : 'Human field edits saved.'
      )
      await loadHistory()
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setErrorMsg(apiErr || 'Unable to save extraction review.')
    } finally {
      setReviewSaving(false)
    }
  }

  const openDraftModal = async () => {
    if (!active) return
    const valOf = (name: string) => {
      const ed = fieldEdits[name]
      if (ed && (ed.action === 'accept' || ed.action === 'correct') && ed.value) return ed.value
      const orig = active.extracted_fields.find((f) => f.field_name === name)
      return orig?.normalized_value ?? ''
    }
    setDraftForm({
      grant_id: grants[0]?.id ?? '',
      project_id: projects[0]?.id ?? '',
      transaction_reference: valOf('invoice_number') || `REF-${active.id.slice(0, 8).toUpperCase()}`,
      invoice_reference: valOf('invoice_number'),
      expense_date: valOf('invoice_date') || new Date().toISOString().slice(0, 10),
      category: 'Equipment',
      amount: valOf('total_amount'),
      description: valOf('vendor_name')
        ? `Prefilled from ProofExtract: ${valOf('vendor_name')}`
        : 'Prefilled from verified document extraction',
    })
    setDraftModalOpen(true)
    try {
      const [gRes, pRes] = await Promise.all([
        grantsApi.list(orgId, { page_size: 100 }),
        projectsApi.list(orgId, { page_size: 100 }),
      ])
      setGrants(gRes.data)
      setProjects(pRes.data)
      setDraftForm((prev) => ({
        ...prev,
        grant_id: prev.grant_id || gRes.data[0]?.id || '',
        project_id: prev.project_id || pRes.data[0]?.id || '',
      }))
    } catch {
      // handled cleanly by empty selects if unreachable
    }
  }

  const handleCreateDraftSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (!active) return
    setDraftSaving(true)
    setErrorMsg(null)
    try {
      const res = await proofextractApi.createDraftExpenditure(orgId, active.id, {
        grant_id: draftForm.grant_id,
        project_id: draftForm.project_id,
        transaction_reference: draftForm.transaction_reference,
        invoice_reference: draftForm.invoice_reference || null,
        expense_date: draftForm.expense_date,
        category: draftForm.category,
        amount: draftForm.amount,
        currency: 'INR',
        description: draftForm.description,
      })
      setDraftModalOpen(false)
      setInfoMsg(
        `Created draft expenditure (${res.data.amount} INR, status: ${res.data.status}) linked to document v${version.version_number}. Posting remains a separate authorized step.`
      )
      await loadHistory()
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setErrorMsg(apiErr || 'Unable to create expenditure draft from extraction.')
    } finally {
      setDraftSaving(false)
    }
  }

  return (
    <Card
      title={`ProofExtract AI-Assisted Field Suggestions (Document v${version.version_number})`}
      subtitle="AI-assisted suggestions only. Original PDF/image bytes and model outputs are preserved; human confirmation is required before creating an unposted expenditure draft."
    >
      <div className="space-y-4">
        {errorMsg && <Alert variant="danger" message={errorMsg} onDismiss={() => setErrorMsg(null)} />}
        {infoMsg && <Alert variant="info" message={infoMsg} onDismiss={() => setInfoMsg(null)} />}

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2 text-xs text-text-secondary">
            <span>File: {version.original_filename}</span>
            <span>·</span>
            <span>History runs: {history.length}</span>
            {active && (
              <>
                <span>·</span>
                <Badge label={active.status.toUpperCase()} variant={statusBadgeVariant(active.status)} />
                <span>
                  Engine: {active.engine_name ?? 'native'} ({active.model_version ?? 'n/a'})
                </span>
              </>
            )}
          </div>
          <div className="flex flex-wrap gap-2">
            {canEdit && (
              <Button
                variant="primary"
                size="sm"
                isLoading={running}
                loadingText="Running OCR..."
                onClick={() => void handleRunExtraction()}
              >
                Extract Fields (AI Suggestion)
              </Button>
            )}
            {active?.raw_text_preview && (
              <Button
                variant="tertiary"
                size="sm"
                onClick={() => setShowRawText((prev) => !prev)}
              >
                {showRawText ? 'Hide Extracted Text' : 'Inspect Source Text'}
              </Button>
            )}
          </div>
        </div>

        {loading && <p className="text-sm text-text-muted">Loading ProofExtract status...</p>}

        {active && (
          <div className="space-y-4 border-t border-border-default pt-4">
            {active.abstention_reasons.length > 0 && (
              <Alert
                variant="warning"
                message={`Manual review required (${active.abstention_reasons.join(', ')}). Never accept unverified or ambiguous amounts without checking the document preview.`}
              />
            )}

            {showRawText && active.raw_text_preview && (
              <pre className="p-3 bg-surface-subtle border border-border-default rounded text-xs text-text-primary overflow-x-auto whitespace-pre-wrap max-h-56">
                {active.raw_text_preview}
              </pre>
            )}

            <div className="overflow-x-auto">
              <table className="w-full text-sm border-collapse">
                <thead>
                  <tr className="border-b border-border-default text-left text-xs text-text-secondary">
                    <th className="py-2 pr-3">Field</th>
                    <th className="py-2 pr-3">Original Model Suggestion</th>
                    <th className="py-2 pr-3">Source / Confidence</th>
                    <th className="py-2 pr-3">Human Review Action</th>
                    <th className="py-2">Confirmed / Edited Value</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-default">
                  {active.extracted_fields.map((f) => {
                    const edit = fieldEdits[f.field_name] ?? {
                      action: f.normalized_value ? 'accept' : 'mark_unavailable',
                      value: f.normalized_value ?? '',
                    }
                    return (
                      <tr key={f.field_name}>
                        <td className="py-2 pr-3 font-medium text-text-primary">{f.field_name}</td>
                        <td className="py-2 pr-3 font-mono text-xs text-text-primary">
                          {f.normalized_value ?? <span className="text-text-muted">Not detected</span>}
                          {f.warnings.length > 0 && (
                            <p className="text-xs text-warning mt-0.5">{f.warnings[0]}</p>
                          )}
                        </td>
                        <td className="py-2 pr-3 text-xs text-text-secondary">
                          <Badge label={f.validation_status} variant={f.validation_status === 'valid' ? 'success' : 'warning'} />
                          {f.page_number && <span className="ml-1.5">p.{f.page_number} ({f.method})</span>}
                          {f.bbox && (
                            <span className="block text-[11px] font-mono text-text-muted">
                              bbox: [{f.bbox.x0.toFixed(2)}, {f.bbox.y0.toFixed(2)}, {f.bbox.x1.toFixed(2)}, {f.bbox.y1.toFixed(2)}]
                            </span>
                          )}
                          {f.heuristic_confidence != null && (
                            <span className="block text-[11px] text-text-muted">
                              Heuristic: {(f.heuristic_confidence * 100).toFixed(0)}% (uncalibrated)
                            </span>
                          )}
                        </td>
                        <td className="py-2 pr-3">
                          <select
                            aria-label={`Review action for ${f.field_name}`}
                            disabled={!canEdit || active.status === 'confirmed'}
                            value={edit.action}
                            onChange={(e) =>
                              setFieldEdits({
                                ...fieldEdits,
                                [f.field_name]: {
                                  ...edit,
                                  action: e.target.value as 'accept' | 'correct' | 'reject' | 'mark_unavailable',
                                },
                              })
                            }
                            className="px-2 py-1 text-xs border border-border-default rounded bg-surface-card"
                          >
                            <option value="accept">Accept suggestion</option>
                            <option value="correct">Correct value</option>
                            <option value="reject">Reject field</option>
                            <option value="mark_unavailable">Mark unavailable</option>
                          </select>
                        </td>
                        <td className="py-2">
                          <input
                            aria-label={`Reviewed value for ${f.field_name}`}
                            disabled={!canEdit || active.status === 'confirmed' || edit.action !== 'correct'}
                            value={edit.action === 'reject' || edit.action === 'mark_unavailable' ? '' : edit.value}
                            onChange={(e) =>
                              setFieldEdits({
                                ...fieldEdits,
                                [f.field_name]: { ...edit, action: 'correct', value: e.target.value },
                              })
                            }
                            placeholder={edit.action === 'correct' ? 'Enter corrected value' : '—'}
                            className="w-full px-2 py-1 text-xs border border-border-default rounded bg-surface-card"
                          />
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            </div>

            {canEdit && (
              <div className="flex flex-wrap items-center justify-between gap-3 pt-2">
                <div className="flex flex-wrap gap-2">
                  {active.status !== 'confirmed' && active.status !== 'rejected' && (
                    <>
                      <Button
                        size="sm"
                        variant="secondary"
                        isLoading={reviewSaving}
                        onClick={() => void handleSubmitReview('save_edits')}
                      >
                        Save Edits
                      </Button>
                      <Button
                        size="sm"
                        variant="primary"
                        onClick={() => setConfirmModalOpen(true)}
                      >
                        Confirm Suggestions
                      </Button>
                      <Button
                        size="sm"
                        variant="destructive"
                        onClick={() => void handleSubmitReview('reject_extraction')}
                      >
                        Reject All
                      </Button>
                    </>
                  )}
                  {active.status === 'confirmed' && !active.prefilled_expenditure_id && (
                    <Button size="sm" variant="primary" onClick={() => void openDraftModal()}>
                      Prefill Unposted Expenditure Draft →
                    </Button>
                  )}
                  {active.prefilled_expenditure_id && (
                    <Link
                      to={`${basePath}/expenditures/${active.prefilled_expenditure_id}`}
                      className="text-xs font-medium text-link hover:underline self-center"
                    >
                      View Created Expenditure Draft →
                    </Link>
                  )}
                </div>
                {active.corrections.length > 0 && (
                  <span className="text-xs text-text-muted">
                    {active.corrections.length} human review/correction audit event(s) recorded
                  </span>
                )}
              </div>
            )}
          </div>
        )}
      </div>

      <Modal
        isOpen={confirmModalOpen}
        onClose={() => setConfirmModalOpen(false)}
        title="Confirm ProofExtract Suggestions"
        description="Confirming preserves the original AI model output separately and allows prefilling an unposted expenditure draft."
      >
        <div className="space-y-4">
          <Input
            id="pe-confirm-rationale"
            label="Review Rationale (optional)"
            value={reviewRationale}
            onChange={(e) => setReviewRationale(e.target.value)}
            placeholder="Verified against invoice scan p.1"
          />
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setConfirmModalOpen(false)}>
              Cancel
            </Button>
            <Button
              variant="primary"
              isLoading={reviewSaving}
              onClick={() => void handleSubmitReview('confirm')}
            >
              Confirm Reviewed Fields
            </Button>
          </div>
        </div>
      </Modal>

      <Modal
        isOpen={draftModalOpen}
        onClose={() => setDraftModalOpen(false)}
        title="Create Unposted Expenditure Draft"
        description="Prefills an unposted draft expenditure linked to this immutable document version. Financial posting requires explicit review on the expenditure ledger."
      >
        <form onSubmit={handleCreateDraftSubmit} className="space-y-3">
          <Select
            id="pe-draft-grant"
            label="Grant"
            required
            value={draftForm.grant_id}
            onChange={(e) => setDraftForm({ ...draftForm, grant_id: e.target.value })}
          >
            {grants.map((g) => (
              <option key={g.id} value={g.id}>
                {g.grant_name}
              </option>
            ))}
          </Select>
          <Select
            id="pe-draft-project"
            label="Project"
            required
            value={draftForm.project_id}
            onChange={(e) => setDraftForm({ ...draftForm, project_id: e.target.value })}
          >
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </Select>
          <Input
            id="pe-draft-txn"
            label="Transaction Reference"
            required
            value={draftForm.transaction_reference}
            onChange={(e) => setDraftForm({ ...draftForm, transaction_reference: e.target.value })}
          />
          <Input
            id="pe-draft-inv"
            label="Invoice Reference"
            value={draftForm.invoice_reference}
            onChange={(e) => setDraftForm({ ...draftForm, invoice_reference: e.target.value })}
          />
          <Input
            id="pe-draft-date"
            label="Expense Date"
            type="date"
            required
            value={draftForm.expense_date}
            onChange={(e) => setDraftForm({ ...draftForm, expense_date: e.target.value })}
          />
          <Input
            id="pe-draft-amount"
            label="Amount (INR)"
            required
            value={draftForm.amount}
            onChange={(e) => setDraftForm({ ...draftForm, amount: e.target.value })}
          />
          <Input
            id="pe-draft-desc"
            label="Description"
            required
            value={draftForm.description}
            onChange={(e) => setDraftForm({ ...draftForm, description: e.target.value })}
          />
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={() => setDraftModalOpen(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" isLoading={draftSaving} loadingText="Creating Draft...">
              Create Unposted Draft
            </Button>
          </div>
        </form>
      </Modal>
    </Card>
  )
}
