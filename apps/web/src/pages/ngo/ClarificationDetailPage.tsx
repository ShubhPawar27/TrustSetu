import { PageHeader } from '@/components/PageHeader'
import { useEffect, useState, type FormEvent } from 'react'
import { Link, useParams } from 'react-router-dom'
import {
  DOCUMENT_TYPE_LABELS,
  documentsApi,
  ngoClarificationsApi,
  type DocumentDto,
  type DocumentProcessingStatus,
  type DocumentScanStatus,
  type DocumentType,
  type DocumentVersionDto,
  type ReviewCaseDetailDto,
  type ReviewCaseEvidenceLinkDto,
} from '@/lib/api'
import { useAuth } from '@/features/auth/AuthContext'
import { canManageNgoFinance } from '@/lib/permissions'
import { Alert } from '@/components/Alert'
import { Badge } from '@/components/Badge'
import { Button } from '@/components/Button'
import { Card } from '@/components/Card'
import { DocumentViewerModal, triggerAuthorizedDownload } from '@/components/DocumentViewerModal'
import { ErrorPanel } from '@/components/ErrorPanel'
import { FinancialMetricTile } from '@/components/FinancialMetricTile'
import { Input, Select, Textarea } from '@/components/FormField'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import { ReviewCaseStatusBadge, ReviewEventBadge } from '@/components/ReviewCaseBadge'

function linkToDocVersion(link: ReviewCaseEvidenceLinkDto): DocumentVersionDto {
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

export function ClarificationDetailPage() {
  const { organizationId, caseId = '' } = useParams<{ organizationId: string; caseId: string }>()
  const { user } = useAuth()
  const orgId = organizationId || user?.organization_memberships?.[0]?.organization_id || ''
  const canSubmit = canManageNgoFinance(user, orgId)

  const [detail, setDetail] = useState<ReviewCaseDetailDto | null>(null)
  const [orgDocs, setOrgDocs] = useState<DocumentDto[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  // Clarification submission form state (preserved on validation error)
  const [responseMessage, setResponseMessage] = useState('')
  const [attachmentMode, setAttachmentMode] = useState<'none' | 'existing' | 'upload'>('none')
  const [selectedDocVersionId, setSelectedDocVersionId] = useState('')
  const [uploadTitle, setUploadTitle] = useState('')
  const [uploadDocType, setUploadDocType] = useState<DocumentType>('invoice')
  const [uploadFile, setUploadFile] = useState<File | null>(null)

  const [submitting, setSubmitting] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [formSuccess, setFormSuccess] = useState<string | null>(null)

  const [viewerTarget, setViewerTarget] = useState<{
    orgId: string
    documentId: string
    documentTitle: string
    version: DocumentVersionDto
  } | null>(null)

  const loadData = async () => {
    if (!orgId || !caseId) return
    setLoading(true)
    setError(null)
    try {
      const [caseRes, docsRes] = await Promise.all([
        ngoClarificationsApi.getDetail(orgId, caseId),
        documentsApi.list(orgId, { page: 1, page_size: 50 }),
      ])
      setDetail(caseRes.data)
      setOrgDocs(docsRes.data.filter((d) => Boolean(d.latest_version)))
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(msg || 'Failed to load clarification request details.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadData()
  }, [orgId, caseId])

  const handleSubmitResponse = async (e: FormEvent) => {
    e.preventDefault()
    if (!detail) return
    const trimmed = responseMessage.trim()
    if (!trimmed) {
      setFormError('Please provide a clear explanation in your clarification response.')
      return
    }

    setSubmitting(true)
    setFormError(null)
    setFormSuccess(null)

    try {
      let attachVersionId: string | null = null
      if (attachmentMode === 'existing') {
        if (!selectedDocVersionId) {
          setFormError('Select an existing document version or choose "No attachment".')
          setSubmitting(false)
          return
        }
        attachVersionId = selectedDocVersionId
      } else if (attachmentMode === 'upload') {
        if (!uploadFile || !uploadTitle.trim()) {
          setFormError('Provide a document title and choose a PDF/JPEG/PNG file to upload.')
          setSubmitting(false)
          return
        }
        const upRes = await documentsApi.upload(orgId, {
          title: uploadTitle.trim(),
          document_type: uploadDocType,
          file: uploadFile,
        })
        attachVersionId = upRes.data.version.id
      }

      const latestClarificationEvent = [...detail.events]
        .reverse()
        .find((ev) => ev.event_type === 'clarification_requested')

      const updated = await ngoClarificationsApi.submitResponse(orgId, detail.id, {
        message: trimmed,
        document_version_id: attachVersionId,
        clarification_event_id: latestClarificationEvent?.id ?? null,
        expected_version: detail.version,
      })
      setDetail(updated.data)
      setResponseMessage('')
      setAttachmentMode('none')
      setSelectedDocVersionId('')
      setUploadTitle('')
      setUploadFile(null)
      setFormSuccess('Clarification response submitted to the assigned reviewer.')
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setFormError(msg || 'Failed to submit clarification response.')
    } finally {
      setSubmitting(false)
    }
  }

  if (loading) {
    return (
      <div className="page-layout space-y-6">
        <LoadingSkeleton className="h-10 w-80" />
        <LoadingSkeleton className="h-44" />
        <LoadingSkeleton className="h-64" />
      </div>
    )
  }

  if (error || !detail) {
    return (
      <div className="page-layout space-y-4">
        <Link to={`/dashboard/${orgId}/clarifications`} className="text-sm text-link hover:underline">
          ← Back to Clarification Requests
        </Link>
        <ErrorPanel message={error || 'Review case not found.'} />
        <Button variant="secondary" size="sm" onClick={() => void loadData()}>
          Retry
        </Button>
      </div>
    )
  }

  const latestQuestion = [...detail.events]
    .reverse()
    .find((ev) => ev.event_type === 'clarification_requested')
  const isClarificationRequested = detail.status === 'clarification_requested'

  return (
    <div className="page-layout space-y-6">
      <PageHeader className="border-b border-border-default pb-4 space-y-1">
        <Link
          to={`/dashboard/${orgId}/clarifications`}
          className="text-xs font-medium text-link hover:underline"
        >
          ← Back to Clarification Inbox
        </Link>
        <div className="flex flex-wrap items-center gap-2.5">
          <h1 className="text-h1 font-semibold text-text-primary">Review Case &amp; Clarification</h1>
          <Badge label={detail.rule_code} variant="warning" />
          <ReviewCaseStatusBadge status={detail.status} />
        </div>
        <p className="text-xs text-text-secondary">
          Grant: <strong>{detail.grant_name}</strong> · Assigned Reviewer:{' '}
          <strong>{detail.assigned_reviewer_name || 'Pending assignment'}</strong>
        </p>
      </PageHeader>

      <Alert variant="warning" message={detail.disclaimer} />

      {formSuccess && <Alert variant="success" message={formSuccess} />}

      {/* Reviewer's Active Question Banner */}
      {isClarificationRequested && latestQuestion && (
        <Card
          title="Reviewer Clarification Question (Response Requested)"
          subtitle={`Requested ${new Date(latestQuestion.created_at).toLocaleString('en-IN')} by ${
            latestQuestion.actor_display_name || 'Reviewer'
          }`}
        >
          <p className="text-sm text-text-primary whitespace-pre-wrap">{latestQuestion.message}</p>
        </Card>
      )}

      {/* Finding Summary & Amounts */}
      <Card title="GrantTrace Finding Summary">
        <p className="text-sm text-text-primary leading-relaxed">{detail.finding_summary}</p>
      </Card>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <FinancialMetricTile label="Observed Amount" amount={detail.observed_amount} />
        <FinancialMetricTile label="Expected Amount" amount={detail.expected_amount} emphasis="info" />
        <FinancialMetricTile
          label="Difference Amount"
          amount={detail.difference_amount}
          emphasis="warning"
        />
      </div>

      {/* Clarification Submission Form (only when clarification_requested) */}
      {isClarificationRequested && canSubmit && (
        <Card
          title="Submit Clarification Response"
          subtitle="Provide your written explanation and optionally upload or link a private supporting document"
        >
          <form onSubmit={handleSubmitResponse} className="space-y-4">
            {formError && <ErrorPanel message={formError} />}

            <Textarea
              id="ngo-clarification-response"
              label="Explanation / Clarification Response"
              name="message"
              required
              rows={4}
              value={responseMessage}
              onChange={(e) => setResponseMessage(e.target.value)}
              placeholder="Explain the transaction context, correction batch, or invoice documentation."
            />

            <div className="space-y-3 p-3.5 rounded-md border border-border-default bg-surface-subtle/40">
              <p className="text-xs font-semibold text-text-secondary uppercase">
                Supporting Evidence Attachment (Optional)
              </p>
              <div className="flex flex-wrap gap-3 text-xs">
                <label className="inline-flex items-center gap-1.5 cursor-pointer">
                  <input
                    type="radio"
                    name="attachMode"
                    checked={attachmentMode === 'none'}
                    onChange={() => setAttachmentMode('none')}
                  />
                  No document attachment
                </label>
                <label className="inline-flex items-center gap-1.5 cursor-pointer">
                  <input
                    type="radio"
                    name="attachMode"
                    checked={attachmentMode === 'existing'}
                    onChange={() => setAttachmentMode('existing')}
                  />
                  Attach existing private document version
                </label>
                <label className="inline-flex items-center gap-1.5 cursor-pointer">
                  <input
                    type="radio"
                    name="attachMode"
                    checked={attachmentMode === 'upload'}
                    onChange={() => setAttachmentMode('upload')}
                  />
                  Upload new private evidence document
                </label>
              </div>

              {attachmentMode === 'existing' && (
                <Select
                  id="ngo-clarification-doc-ver"
                  label="Select Uploaded Document Version"
                  name="document_version_id"
                  value={selectedDocVersionId}
                  onChange={(e) => setSelectedDocVersionId(e.target.value)}
                >
                  <option value="">Select a document...</option>
                  {orgDocs
                    .filter(
                      (d) =>
                        d.latest_version &&
                        d.latest_version.processing_status !== 'quarantined' &&
                        d.latest_version.scan_status !== 'infected'
                    )
                    .map((d) => (
                      <option key={d.latest_version!.id} value={d.latest_version!.id}>
                        {d.title} (v{d.latest_version!.version_number} ·{' '}
                        {d.latest_version!.original_filename})
                      </option>
                    ))}
                </Select>
              )}

              {attachmentMode === 'upload' && (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  <Input
                    id="ngo-clarification-upload-title"
                    label="Document Title"
                    name="uploadTitle"
                    required
                    value={uploadTitle}
                    onChange={(e) => setUploadTitle(e.target.value)}
                    placeholder="e.g. Vendor Credit Note INV-104"
                  />
                  <Select
                    id="ngo-clarification-upload-type"
                    label="Document Type"
                    name="uploadDocType"
                    value={uploadDocType}
                    onChange={(e) => setUploadDocType(e.target.value as DocumentType)}
                  >
                    {Object.entries(DOCUMENT_TYPE_LABELS).map(([k, v]) => (
                      <option key={k} value={k}>
                        {v}
                      </option>
                    ))}
                  </Select>
                  <div className="md:col-span-2">
                    <label
                      htmlFor="clarification-file"
                      className="block text-sm font-medium text-text-primary mb-1"
                    >
                      Private File (PDF, JPEG, or PNG)
                    </label>
                    <input
                      id="clarification-file"
                      type="file"
                      accept=".pdf,.jpg,.jpeg,.png"
                      onChange={(e) => setUploadFile(e.target.files?.[0] ?? null)}
                      className="block w-full text-sm text-text-secondary"
                    />
                  </div>
                </div>
              )}
            </div>

            <div className="flex justify-end">
              <Button type="submit" variant="primary" disabled={submitting}>
                {submitting ? 'Submitting Response...' : 'Submit Clarification Response'}
              </Button>
            </div>
          </form>
        </Card>
      )}

      {/* Case Evidence Links */}
      {detail.case_evidence_links.length > 0 && (
        <Card title="Linked Private Evidence">
          <ul className="divide-y divide-border-default text-sm">
            {detail.case_evidence_links.map((l) => {
              const ver = linkToDocVersion(l)
              return (
                <li key={l.id} className="py-2.5 flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="font-medium text-text-primary">{l.document_title}</p>
                    <p className="text-xs text-text-muted">
                      {l.original_filename} · v{l.version_number} · Scope:{' '}
                      {l.target_type.replace(/_/g, ' ')}
                    </p>
                  </div>
                  <div className="flex gap-2">
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={l.processing_status === 'quarantined'}
                      onClick={() =>
                        setViewerTarget({
                          orgId: l.organization_id,
                          documentId: l.document_id,
                          documentTitle: l.document_title,
                          version: ver,
                        })
                      }
                    >
                      Preview
                    </Button>
                    <Button
                      size="sm"
                      variant="tertiary"
                      disabled={l.processing_status === 'quarantined'}
                      onClick={() =>
                        void triggerAuthorizedDownload(l.organization_id, l.document_id, ver)
                      }
                    >
                      Download
                    </Button>
                  </div>
                </li>
              )
            })}
          </ul>
        </Card>
      )}

      {/* NGO-visible Timeline (Backend excludes internal 'note' events) */}
      <Card
        title="Case History & Decisions"
        subtitle="Chronological communication log with the assigned reviewer"
      >
        {detail.events.length === 0 ? (
          <p className="text-sm text-text-muted">No review events recorded yet.</p>
        ) : (
          <ol className="space-y-3">
            {detail.events.map((ev) => {
              const linked = ev.document_version_id
                ? detail.case_evidence_links.find(
                    (l) => l.document_version_id === ev.document_version_id
                  )
                : undefined
              return (
                <li key={ev.id} className="p-3.5 rounded-md border border-border-default">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <ReviewEventBadge eventType={ev.event_type} />
                      <span className="text-xs font-medium text-text-primary">
                        {ev.actor_display_name || 'User'}
                      </span>
                      {ev.actor_role_label && (
                        <span className="text-xs text-text-muted">({ev.actor_role_label})</span>
                      )}
                    </div>
                    <span className="text-xs text-text-muted">
                      {new Date(ev.created_at).toLocaleString('en-IN')}
                    </span>
                  </div>
                  {ev.message && (
                    <p className="mt-2 text-sm text-text-primary whitespace-pre-wrap">{ev.message}</p>
                  )}
                  {ev.document_version_id && linked && (
                    <div className="mt-2 flex items-center gap-2 text-xs text-text-secondary">
                      <span>Attachment: {ev.document_title || ev.document_filename}</span>
                      <Button
                        size="sm"
                        variant="secondary"
                        onClick={() =>
                          setViewerTarget({
                            orgId: linked.organization_id,
                            documentId: linked.document_id,
                            documentTitle: linked.document_title,
                            version: linkToDocVersion(linked),
                          })
                        }
                      >
                        Preview
                      </Button>
                    </div>
                  )}
                </li>
              )
            })}
          </ol>
        )}
      </Card>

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
