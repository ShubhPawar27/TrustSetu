import { PageHeader } from '@/components/PageHeader'
import { useEffect, useState, type FormEvent } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  reportsApi,
  reviewCasesApi,
  type DocumentProcessingStatus,
  type DocumentScanStatus,
  type DocumentVersionDto,
  type ReviewCaseDetailDto,
  type ReviewCaseEvidenceLinkDto,
  type ReviewerCaseActionType,
} from '@/lib/api'
import { formatINR } from '@/lib/permissions'
import { Alert } from '@/components/Alert'
import { Badge } from '@/components/Badge'
import { Button } from '@/components/Button'
import { Card } from '@/components/Card'
import { DataTable, type TableColumn } from '@/components/DataTable'
import { DocumentViewerModal, triggerAuthorizedDownload } from '@/components/DocumentViewerModal'
import { ErrorPanel } from '@/components/ErrorPanel'
import { FinancialMetricTile } from '@/components/FinancialMetricTile'
import { Select, Textarea } from '@/components/FormField'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import { Modal } from '@/components/Modal'
import { ReviewCaseStatusBadge, ReviewEventBadge } from '@/components/ReviewCaseBadge'
import { ExplainMyAlertPanel } from '@/components/explainmyalert/ExplainMyAlertPanel'

interface ActionDialogConfig {
  action: Exclude<ReviewerCaseActionType, 'start_review'>
  title: string
  description: string
  confirmLabel: string
  confirmVariant: 'primary' | 'destructive' | 'secondary'
  isTerminal: boolean
  messageLabel: string
  messagePlaceholder: string
}

const ACTION_DIALOGS: Record<Exclude<ReviewerCaseActionType, 'start_review'>, ActionDialogConfig> = {
  request_clarification: {
    action: 'request_clarification',
    title: 'Request NGO Clarification',
    description:
      'Send a clear question or evidence request to the NGO. The NGO will see this message and can respond with an explanation and supporting document.',
    confirmLabel: 'Send Clarification Request',
    confirmVariant: 'primary',
    isTerminal: false,
    messageLabel: 'Clarification Question / Requested Evidence',
    messagePlaceholder:
      'Explain what discrepancy or supporting document needs NGO clarification (e.g. duplicate invoice verification or voucher details).',
  },
  add_note: {
    action: 'add_note',
    title: 'Add Internal Reviewer Note',
    description:
      'Record an institutional working note on this case timeline. Internal notes are visible only to authorized reviewers and are never shown to NGOs or the public.',
    confirmLabel: 'Save Internal Note',
    confirmVariant: 'secondary',
    isTerminal: false,
    messageLabel: 'Internal Institutional Note',
    messagePlaceholder: 'Enter working notes or evidence verification observations.',
  },
  resolve: {
    action: 'resolve',
    title: 'Mark Case Resolved',
    description:
      'Finalize this case as Resolved. Terminal decisions are immutable and append-only once recorded.',
    confirmLabel: 'Confirm Resolve Decision',
    confirmVariant: 'primary',
    isTerminal: true,
    messageLabel: 'Resolution Rationale (Mandatory)',
    messagePlaceholder: 'State why the finding or clarification response satisfies institutional verification.',
  },
  mark_unsubstantiated: {
    action: 'mark_unsubstantiated',
    title: 'Mark Finding Unsubstantiated',
    description:
      'Finalize this case as Unsubstantiated (e.g., deterministic trigger is explained by valid context). Terminal decisions are immutable once recorded.',
    confirmLabel: 'Confirm Unsubstantiated Decision',
    confirmVariant: 'secondary',
    isTerminal: true,
    messageLabel: 'Rationale for Unsubstantiated Determination (Mandatory)',
    messagePlaceholder: 'Explain why available evidence shows the review candidate is unsubstantiated.',
  },
  escalate: {
    action: 'escalate',
    title: 'Escalate Case',
    description:
      'Finalize this case as Escalated for senior institutional follow-up. Terminal decisions are immutable once recorded.',
    confirmLabel: 'Confirm Escalation Decision',
    confirmVariant: 'destructive',
    isTerminal: true,
    messageLabel: 'Escalation Rationale (Mandatory)',
    messagePlaceholder: 'Document the unresolved risk or discrepancy requiring escalation.',
  },
}

function linkToDocVersionDto(link: ReviewCaseEvidenceLinkDto): DocumentVersionDto {
  return {
    id: link.document_version_id,
    organization_id: link.organization_id,
    document_id: link.document_id,
    version_number: link.version_number,
    original_filename: link.original_filename,
    mime_type: link.mime_type,
    size_bytes: link.size_bytes,
    sha256_checksum: link.sha256_checksum,
    processing_status: link.processing_status as DocumentProcessingStatus,
    scan_status: link.scan_status as DocumentScanStatus,
    scanned_at: null,
    uploaded_by: '',
    uploaded_at: link.uploaded_at || '',
  }
}

export function CaseDetailPage() {
  const { caseId = '' } = useParams<{ caseId: string }>()
  const [detail, setDetail] = useState<ReviewCaseDetailDto | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const [submitting, setSubmitting] = useState(false)
  const [actionError, setActionError] = useState<string | null>(null)
  const [actionSuccess, setActionSuccess] = useState<string | null>(null)

  const [activeDialog, setActiveDialog] = useState<ActionDialogConfig | null>(null)
  const [dialogMessage, setDialogMessage] = useState('')
  const [dialogDocVerId, setDialogDocVerId] = useState('')
  const [dialogFormError, setDialogFormError] = useState<string | null>(null)

  const [viewerTarget, setViewerTarget] = useState<{
    orgId: string
    documentId: string
    documentTitle: string
    version: DocumentVersionDto
  } | null>(null)

  const loadDetail = async () => {
    setLoading(true)
    setError(null)
    try {
      const res = await reviewCasesApi.getDetail(caseId)
      setDetail(res.data)
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(msg || 'Failed to load review case details.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (caseId) {
      void loadDetail()
    }
  }, [caseId])

  const handleStartReview = async () => {
    if (!detail) return
    setSubmitting(true)
    setActionError(null)
    setActionSuccess(null)
    try {
      const res = await reviewCasesApi.executeAction(detail.id, {
        action: 'start_review',
        expected_version: detail.version,
      })
      setDetail(res.data)
      setActionSuccess('Case moved to Under Review.')
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setActionError(msg || 'Could not start review.')
    } finally {
      setSubmitting(false)
    }
  }

  const openActionDialog = (action: Exclude<ReviewerCaseActionType, 'start_review'>) => {
    setActiveDialog(ACTION_DIALOGS[action])
    setDialogMessage('')
    setDialogDocVerId('')
    setDialogFormError(null)
  }

  const handleDialogSubmit = async (e: FormEvent) => {
    e.preventDefault()
    if (!detail || !activeDialog) return
    const trimmed = dialogMessage.trim()
    if (!trimmed) {
      setDialogFormError('A clear message or rationale is required.')
      return
    }
    setSubmitting(true)
    setDialogFormError(null)
    setActionError(null)
    setActionSuccess(null)
    try {
      const res = await reviewCasesApi.executeAction(detail.id, {
        action: activeDialog.action,
        message: trimmed,
        document_version_id: dialogDocVerId || undefined,
        expected_version: detail.version,
      })
      setDetail(res.data)
      setActiveDialog(null)
      setDialogMessage('')
      setDialogDocVerId('')
      setActionSuccess(`Recorded action: ${activeDialog.title}.`)
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setDialogFormError(msg || 'Failed to submit review action.')
    } finally {
      setSubmitting(false)
    }
  }

  if (loading) {
    return (
      <div className="page-layout space-y-6">
        <LoadingSkeleton className="h-10 w-96" />
        <LoadingSkeleton className="h-40" />
        <LoadingSkeleton className="h-64" />
      </div>
    )
  }

  if (error || !detail) {
    return (
      <div className="page-layout space-y-4">
        <Link to="/review/cases" className="text-sm text-link hover:underline">
          ← Back to Case Queue
        </Link>
        <ErrorPanel message={error || 'Review case not found.'} />
        <Button variant="secondary" size="sm" onClick={() => void loadDetail()}>
          Retry
        </Button>
      </div>
    )
  }

  const isClosed = Boolean(detail.closed_at)
  const actions = new Set(detail.available_actions)
  const readyEvidenceLinks = detail.case_evidence_links.filter(
    (l) => l.processing_status !== 'quarantined' && l.scan_status !== 'infected'
  )

  const evidenceColumns: Array<TableColumn<ReviewCaseEvidenceLinkDto>> = [
    {
      key: 'doc',
      header: 'Private Document',
      render: (l) => (
        <div>
          <p className="font-medium text-text-primary">{l.document_title}</p>
          <p className="text-xs text-text-muted">
            {l.original_filename} · v{l.version_number} · SHA256{' '}
            <code>{l.sha256_checksum.slice(0, 12)}…</code>
          </p>
        </div>
      ),
    },
    {
      key: 'target',
      header: 'Linked Scope',
      render: (l) => (
        <Badge label={l.target_type.replace(/_/g, ' ').toUpperCase()} variant="info" />
      ),
    },
    {
      key: 'scan',
      header: 'Integrity / Scan',
      render: (l) => (
        <Badge
          label={`${l.processing_status.toUpperCase()} / ${l.scan_status.toUpperCase()}`}
          variant={l.processing_status === 'quarantined' ? 'danger' : 'default'}
        />
      ),
    },
    {
      key: 'actions',
      header: 'Inspect',
      align: 'right',
      render: (l) => {
        const versionDto = linkToDocVersionDto(l)
        return (
          <div className="flex justify-end gap-2">
            <Button
              size="sm"
              variant="secondary"
              disabled={l.processing_status === 'quarantined'}
              onClick={() =>
                setViewerTarget({
                  orgId: l.organization_id,
                  documentId: l.document_id,
                  documentTitle: l.document_title,
                  version: versionDto,
                })
              }
            >
              Preview
            </Button>
            <Button
              size="sm"
              variant="tertiary"
              disabled={l.processing_status === 'quarantined'}
              onClick={() => void triggerAuthorizedDownload(l.organization_id, l.document_id, versionDto)}
            >
              Download
            </Button>
          </div>
        )
      },
    },
  ]

  const calcEntries = Object.entries(detail.calculation_details || {})

  return (
    <div className="page-layout space-y-6">
      {/* Header */}
      <PageHeader className="border-b border-border-default pb-4 flex flex-wrap items-start justify-between gap-4">
        <div className="space-y-1">
          <Link to="/review/cases" className="text-xs font-medium text-link hover:underline">
            ← Back to Assigned Case Queue
          </Link>
          <div className="flex flex-wrap items-center gap-2.5">
            <h1 className="text-h1 font-semibold text-text-primary">Review Case</h1>
            <Badge label={detail.rule_code} variant="warning" />
            <ReviewCaseStatusBadge status={detail.status} />
            <Badge label={`Case v${detail.version}`} variant="default" />
          </div>
          <p className="text-xs text-text-secondary">
            {detail.organization_name} · Grant: <strong>{detail.grant_name}</strong> · Assigned to{' '}
            <strong>{detail.assigned_reviewer_name || 'Unassigned'}</strong>
          </p>
        </div>

        {/* Action Bar */}
        <div className="flex flex-wrap gap-2">
          <Button
            size="sm"
            variant="secondary"
            onClick={() =>
              void reportsApi.downloadCsv(
                `/review/cases/${detail.id}/export`,
                `review_case_${detail.id}.csv`
              )
            }
          >
            Export Case (CSV)
          </Button>
          <Button
            size="sm"
            variant="tertiary"
            onClick={() =>
              void reportsApi.downloadJson(
                `/review/cases/${detail.id}/export`,
                `review_case_${detail.id}.json`
              )
            }
          >
            Export JSON
          </Button>
          {!isClosed && (
            <>
              {actions.has('start_review') && (
                <Button variant="primary" onClick={handleStartReview} disabled={submitting}>
                  Start Review
                </Button>
              )}
              {actions.has('request_clarification') && (
                <Button
                  variant="primary"
                  onClick={() => openActionDialog('request_clarification')}
                  disabled={submitting}
                >
                  Request Clarification
                </Button>
              )}
              {actions.has('add_note') && (
                <Button
                  variant="secondary"
                  onClick={() => openActionDialog('add_note')}
                  disabled={submitting}
                >
                  Add Internal Note
                </Button>
              )}
              {actions.has('resolve') && (
                <Button
                  variant="secondary"
                  onClick={() => openActionDialog('resolve')}
                  disabled={submitting}
                >
                  Resolve
                </Button>
              )}
              {actions.has('mark_unsubstantiated') && (
                <Button
                  variant="secondary"
                  onClick={() => openActionDialog('mark_unsubstantiated')}
                  disabled={submitting}
                >
                  Mark Unsubstantiated
                </Button>
              )}
              {actions.has('escalate') && (
                <Button
                  variant="destructive"
                  onClick={() => openActionDialog('escalate')}
                  disabled={submitting}
                >
                  Escalate
                </Button>
              )}
            </>
          )}
        </div>
      </PageHeader>

      {/* Required Neutrality & Outcome Alerts */}
      <Alert variant="warning" message={detail.disclaimer} />

      {isClosed && (
        <Alert
          variant="info"
          message={`This case was finalized as ${detail.status.toUpperCase()} on ${new Date(
            detail.closed_at!
          ).toLocaleString('en-IN')}. Terminal review decisions are immutable.`}
        />
      )}

      {actionSuccess && <Alert variant="success" message={actionSuccess} />}
      {actionError && <ErrorPanel message={actionError} />}

      {/* Finding Summary & Historical Snapshot Metrics */}
      <Card
        title="GrantTrace Finding Candidate (Historical Snapshot)"
        subtitle={`Ruleset ${detail.ruleset_version} · Rule v${detail.rule_version} · Input fingerprint ${detail.input_fingerprint.slice(
          0,
          12
        )}…`}
      >
        <p className="text-sm text-text-primary leading-relaxed">{detail.finding_summary}</p>
        <p className="text-xs text-text-muted mt-2">
          Reconciled {new Date(detail.reconciliation_started_at).toLocaleString('en-IN')} · Finding
          fingerprint <code>{detail.finding_fingerprint.slice(0, 16)}…</code>
        </p>
      </Card>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <FinancialMetricTile
          label="Observed Amount"
          amount={detail.observed_amount}
          subtitle={detail.observed_amount != null ? 'INR (at evaluation time)' : 'Not applicable'}
        />
        <FinancialMetricTile
          label="Expected Amount"
          amount={detail.expected_amount}
          subtitle={detail.expected_amount != null ? 'INR (at evaluation time)' : 'Not applicable'}
          emphasis="info"
        />
        <FinancialMetricTile
          label="Difference Amount"
          amount={detail.difference_amount}
          subtitle={detail.difference_amount != null ? 'INR variance' : 'Not applicable'}
          emphasis="warning"
        />
      </div>

      {/* Deterministic Calculation Breakdown */}
      <Card title="Deterministic Calculation Details">
        {calcEntries.length === 0 ? (
          <p className="text-sm text-text-muted">No extra calculation parameters recorded.</p>
        ) : (
          <dl className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 text-sm">
            {calcEntries.map(([k, v]) => (
              <div key={k} className="p-2.5 rounded border border-border-default bg-surface-subtle/50">
                <dt className="text-xs font-medium text-text-muted uppercase">{k.replace(/_/g, ' ')}</dt>
                <dd className="mt-0.5 font-mono text-xs text-text-primary break-words">
                  {v == null ? 'null' : typeof v === 'object' ? JSON.stringify(v) : String(v)}
                </dd>
              </div>
            ))}
          </dl>
        )}
      </Card>

      {/* Supporting Records & Live Correction / CSV Import Provenance */}
      <Card
        title="Supporting Ledger Records & Provenance"
        subtitle="Underlying records linked to this finding, including subsequent corrections and CSV batch lineage"
      >
        {detail.supporting_records.length === 0 ? (
          <p className="text-sm text-text-muted">
            No individual sub-records linked (grant-level aggregate balance comparison).
          </p>
        ) : (
          <div className="space-y-3">
            {detail.supporting_records.map((rec) => {
              const d = rec.detail || {}
              const entityType = String(d.entity_type || 'record')
              const csvProv = d.csv_import_provenance as
                | { original_filename?: string; source_row_number?: number; file_sha256?: string }
                | undefined
                | null
              const supersededBy = Array.isArray(d.superseded_by)
                ? (d.superseded_by as Array<Record<string, unknown>>)
                : []
              return (
                <div
                  key={rec.id}
                  className="p-3.5 rounded-md border border-border-default bg-surface-subtle/30 space-y-1.5"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <Badge label={rec.record_role.toUpperCase()} variant="info" />
                      <span className="text-sm font-semibold text-text-primary">
                        {entityType === 'expenditure'
                          ? `${d.transaction_reference || 'Expenditure'} (${d.category || ''})`
                          : entityType === 'budget_allocation'
                          ? `Budget Allocation (${d.category || ''} · Rev ${d.revision_number ?? 1})`
                          : entityType === 'funding_receipt'
                          ? `Funding Receipt (${d.reference_number || 'Unreferenced'})`
                          : String(d.document_title || d.original_filename || 'Document Version')}
                      </span>
                    </div>
                    {(d.amount != null || d.allocated_amount != null) && (
                      <span className="font-semibold text-sm text-text-primary">
                        {formatINR(String(d.amount ?? d.allocated_amount))}
                      </span>
                    )}
                  </div>
                  {entityType === 'expenditure' && (
                    <div className="text-xs text-text-secondary space-y-1">
                      <p>
                        Date: {String(d.expense_date || '')} · Project:{' '}
                        {String(d.project_name || d.project_id || '')} · Invoice:{' '}
                        {String(d.invoice_reference || 'None')} · Current status:{' '}
                        <strong>{String(d.current_status || '').toUpperCase()}</strong>
                      </p>
                      {d.supersedes_expenditure_id ? (
                        <p className="text-status-info">
                          Superseding entry for prior record · Reason: {String(d.correction_reason || '')}
                        </p>
                      ) : null}
                      {supersededBy.length > 0 && (
                        <p className="text-status-warning">
                          Note: Since this finding was evaluated, this expenditure has {supersededBy.length}{' '}
                          superseding correction record(s) (e.g. {String(supersededBy[0]?.transaction_reference || '')}{' '}
                          for {supersededBy[0]?.amount != null ? formatINR(String(supersededBy[0].amount)) : ''}).
                        </p>
                      )}
                      {csvProv && (
                        <p className="text-text-muted">
                          CSV Origin: {csvProv.original_filename} (Row {csvProv.source_row_number}) ·
                          SHA256 <code>{csvProv.file_sha256?.slice(0, 12)}…</code>
                        </p>
                      )}
                    </div>
                  )}
                </div>
              )
            })}
          </div>
        )}
      </Card>

      {/* Phase 15.3 ExplainMyAlert Grounded Explanation & Review Guidance */}
      <ExplainMyAlertPanel
        organizationId={detail.organization_id}
        findingId={detail.finding_id}
        mode="reviewer"
        onUseReviewQuestion={
          actions.has('request_clarification') && !isClosed
            ? (questionText) => {
                openActionDialog('request_clarification')
                setDialogMessage(questionText)
              }
            : undefined
        }
      />

      {/* Private Evidence & Source Observations */}
      <Card
        title="Private Evidence & Source Provenance"
        subtitle="Authorized read-only inspection via server-streamed downloads"
      >
        <DataTable
          caption="Linked Private Evidence"
          columns={evidenceColumns}
          rows={detail.case_evidence_links}
          keyExtractor={(l) => l.id}
          emptyMessage="No private document versions linked to this finding or case yet."
        />

        {detail.source_observations.length > 0 && (
          <div className="mt-4 pt-4 border-t border-border-default space-y-2">
            <h3 className="text-xs font-semibold text-text-muted uppercase">
              Source Provenance Observations
            </h3>
            <ul className="space-y-2 text-xs">
              {detail.source_observations.map((src) => (
                <li
                  key={src.id}
                  className="p-2.5 rounded border border-border-default bg-surface-subtle/30 flex flex-wrap justify-between gap-2"
                >
                  <div>
                    <span className="font-semibold text-text-primary">{src.source_name}</span>{' '}
                    <span className="text-text-muted">({src.source_type})</span>
                    {src.notes && <p className="text-text-secondary mt-0.5">{src.notes}</p>}
                  </div>
                  <Badge label={src.source_status} variant="info" />
                </li>
              ))}
            </ul>
          </div>
        )}
      </Card>

      {/* Append-Only Review Case Event Timeline */}
      <Card
        title="Immutable Case Event History"
        subtitle="Chronological append-only audit of assignments, clarifications, NGO responses, internal notes, and decisions"
      >
        {detail.events.length === 0 ? (
          <p className="text-sm text-text-muted">No review events recorded yet.</p>
        ) : (
          <ol className="space-y-3">
            {detail.events.map((ev) => {
              const linkedEvidence = ev.document_version_id
                ? detail.case_evidence_links.find(
                    (l) => l.document_version_id === ev.document_version_id
                  )
                : undefined
              return (
                <li
                  key={ev.id}
                  className={`p-3.5 rounded-md border ${
                    ev.event_type === 'note'
                      ? 'border-amber-300 bg-amber-50/40'
                      : 'border-border-default bg-surface-card'
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <ReviewEventBadge eventType={ev.event_type} />
                      {ev.event_type === 'note' && (
                        <span className="text-[11px] font-semibold text-amber-800 uppercase">
                          Hidden from NGO
                        </span>
                      )}
                      <span className="text-xs font-medium text-text-primary">
                        {ev.actor_display_name || ev.actor_user_id}
                      </span>
                      {ev.actor_role_label && (
                        <span className="text-xs text-text-muted">({ev.actor_role_label})</span>
                      )}
                    </div>
                    <span className="text-xs text-text-muted">
                      {new Date(ev.created_at).toLocaleString('en-IN')}
                    </span>
                  </div>

                  {ev.previous_status && ev.new_status && ev.previous_status !== ev.new_status && (
                    <p className="text-xs text-text-muted mt-1">
                      Status transition: <strong>{ev.previous_status}</strong> →{' '}
                      <strong>{ev.new_status}</strong>
                    </p>
                  )}

                  {ev.message && (
                    <p className="mt-2 text-sm text-text-primary whitespace-pre-wrap">{ev.message}</p>
                  )}

                  {ev.document_version_id && (
                    <div className="mt-2 pt-2 border-t border-border-default/60 flex flex-wrap items-center justify-between gap-2 text-xs">
                      <span className="text-text-secondary">
                        Attached Evidence:{' '}
                        <strong>{ev.document_title || ev.document_filename || ev.document_version_id}</strong>
                        {ev.document_filename ? ` (${ev.document_filename})` : ''}
                      </span>
                      {linkedEvidence && (
                        <Button
                          size="sm"
                          variant="secondary"
                          disabled={linkedEvidence.processing_status === 'quarantined'}
                          onClick={() =>
                            setViewerTarget({
                              orgId: linkedEvidence.organization_id,
                              documentId: linkedEvidence.document_id,
                              documentTitle: linkedEvidence.document_title,
                              version: linkToDocVersionDto(linkedEvidence),
                            })
                          }
                        >
                          Preview Attachment
                        </Button>
                      )}
                    </div>
                  )}
                </li>
              )
            })}
          </ol>
        )}
      </Card>

      {/* Action Confirmation Modal */}
      {activeDialog && (
        <Modal
          isOpen={Boolean(activeDialog)}
          onClose={() => !submitting && setActiveDialog(null)}
          title={activeDialog.title}
        >
          <form onSubmit={handleDialogSubmit} className="space-y-4">
            <p className="text-sm text-text-secondary">{activeDialog.description}</p>
            {activeDialog.isTerminal && (
              <Alert
                variant="warning"
                message="Finalizing a review case locks the status permanently. This decision will be preserved in the append-only audit log."
              />
            )}
            {dialogFormError && <ErrorPanel message={dialogFormError} />}

            <Textarea
              id="reviewer-action-message"
              label={activeDialog.messageLabel}
              name="message"
              required
              rows={4}
              value={dialogMessage}
              onChange={(e) => setDialogMessage(e.target.value)}
              placeholder={activeDialog.messagePlaceholder}
            />

            {readyEvidenceLinks.length > 0 && (
              <Select
                id="reviewer-action-doc-ver"
                label="Reference Linked Evidence Document (Optional)"
                name="document_version_id"
                value={dialogDocVerId}
                onChange={(e) => setDialogDocVerId(e.target.value)}
              >
                <option value="">None — no document reference attached</option>
                {readyEvidenceLinks.map((l) => (
                  <option key={l.document_version_id} value={l.document_version_id}>
                    {l.document_title} (v{l.version_number} · {l.original_filename})
                  </option>
                ))}
              </Select>
            )}

            <div className="flex justify-end gap-2 pt-3 border-t border-border-default">
              <Button
                type="button"
                variant="secondary"
                disabled={submitting}
                onClick={() => setActiveDialog(null)}
              >
                Cancel
              </Button>
              <Button type="submit" variant={activeDialog.confirmVariant} disabled={submitting}>
                {submitting ? 'Submitting...' : activeDialog.confirmLabel}
              </Button>
            </div>
          </form>
        </Modal>
      )}

      {/* Document Viewer Modal */}
      {viewerTarget && (
        <DocumentViewerModal
          isOpen={Boolean(viewerTarget)}
          onClose={() => setViewerTarget(null)}
          orgId={viewerTarget.orgId}
          documentId={viewerTarget.documentId}
          documentTitle={viewerTarget.documentTitle}
          version={viewerTarget.version}
        />
      )}
    </div>
  )
}
