import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  DOCUMENT_TYPE_LABELS,
  documentsApi,
  evidenceLinksApi,
  formatBytes,
  type DocumentDto,
  type DocumentType,
  type DocumentVersionDto,
  type EvidenceLinkDto,
} from '@/lib/api'
import { Alert } from './Alert'
import { Badge } from './Badge'
import { Button } from './Button'
import { Card } from './Card'
import {
  DocumentViewerModal,
  getScanStatusMeta,
  triggerAuthorizedDownload,
} from './DocumentViewerModal'
import { FileUpload } from './FileUpload'
import { Input, Select } from './FormField'
import { Modal } from './Modal'

interface EntityEvidenceSectionProps {
  orgId: string
  targetType: 'project' | 'grant' | 'funding_receipt' | 'expenditure'
  targetId: string
  targetLabel: string
  canEdit: boolean
  basePath: string
}

function linkToVersionDto(link: EvidenceLinkDto): DocumentVersionDto {
  return {
    id: link.document_version_id,
    organization_id: link.organization_id,
    document_id: link.document_id ?? '',
    version_number: link.version_number ?? 1,
    original_filename: link.original_filename ?? 'document',
    mime_type: link.mime_type ?? 'application/pdf',
    size_bytes: link.size_bytes ?? 0,
    sha256_checksum: link.sha256_checksum ?? '',
    processing_status: link.processing_status ?? 'ready',
    scan_status: link.scan_status ?? 'not_scanned',
    scanned_at: null,
    uploaded_by: link.linked_by,
    uploaded_at: link.created_at,
  }
}

export function EntityEvidenceSection({
  orgId,
  targetType,
  targetId,
  targetLabel,
  canEdit,
  basePath,
}: EntityEvidenceSectionProps) {
  const [links, setLinks] = useState<EvidenceLinkDto[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  // Viewer Modal
  const [viewerTarget, setViewerTarget] = useState<{
    documentId: string
    documentTitle: string
    version: DocumentVersionDto
  } | null>(null)

  // Attach Existing Modal
  const [showAttachExisting, setShowAttachExisting] = useState(false)
  const [orgDocs, setOrgDocs] = useState<DocumentDto[]>([])
  const [selectedDocId, setSelectedDocId] = useState('')
  const [docVersions, setDocVersions] = useState<DocumentVersionDto[]>([])
  const [selectedVersionId, setSelectedVersionId] = useState('')
  const [attaching, setAttaching] = useState(false)
  const [attachError, setAttachError] = useState<string | null>(null)

  // Upload & Link Modal
  const [showUploadModal, setShowUploadModal] = useState(false)
  const [uploadTitle, setUploadTitle] = useState('')
  const [uploadType, setUploadType] = useState<DocumentType>(
    targetType === 'project'
      ? 'project_evidence'
      : targetType === 'expenditure'
        ? 'invoice'
        : 'grant_agreement'
  )
  const [uploadFile, setUploadFile] = useState<File | null>(null)
  const [uploadProgress, setUploadProgress] = useState<number | null>(null)
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState<string | null>(null)

  const loadLinks = async () => {
    setLoading(true)
    setError(null)
    try {
      const params: Record<string, string | number> = { page_size: 50 }
      if (targetType === 'project') params.project_id = targetId
      if (targetType === 'grant') params.grant_id = targetId
      if (targetType === 'funding_receipt') params.funding_receipt_id = targetId
      if (targetType === 'expenditure') params.expenditure_id = targetId
      const res = await evidenceLinksApi.list(orgId, params)
      setLinks(res.data)
    } catch {
      setError('Failed to load supporting evidence links.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadLinks()
  }, [orgId, targetType, targetId])

  const openAttachExisting = async () => {
    setAttachError(null)
    setShowAttachExisting(true)
    try {
      const docsRes = await documentsApi.list(orgId, { page_size: 100 })
      setOrgDocs(docsRes.data)
      if (docsRes.data.length > 0) {
        const firstDocId = docsRes.data[0].id
        setSelectedDocId(firstDocId)
        const versRes = await documentsApi.listVersions(orgId, firstDocId, { page_size: 50 })
        setDocVersions(versRes.data)
        setSelectedVersionId(versRes.data[0]?.id ?? '')
      } else {
        setSelectedDocId('')
        setDocVersions([])
        setSelectedVersionId('')
      }
    } catch {
      setAttachError('Unable to load organization documents for linking.')
    }
  }

  const handleSelectDocChange = async (docId: string) => {
    setSelectedDocId(docId)
    setSelectedVersionId('')
    if (!docId) {
      setDocVersions([])
      return
    }
    try {
      const versRes = await documentsApi.listVersions(orgId, docId, { page_size: 50 })
      setDocVersions(versRes.data)
      setSelectedVersionId(versRes.data[0]?.id ?? '')
    } catch {
      setAttachError('Unable to load document versions.')
    }
  }

  const buildTargetPayload = (versionId: string) => {
    if (targetType === 'project') return { document_version_id: versionId, project_id: targetId }
    if (targetType === 'grant') return { document_version_id: versionId, grant_id: targetId }
    if (targetType === 'expenditure') return { document_version_id: versionId, expenditure_id: targetId }
    return { document_version_id: versionId, funding_receipt_id: targetId }
  }

  const handleAttachExisting = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!selectedVersionId) {
      setAttachError('Select a document version to attach.')
      return
    }
    setAttaching(true)
    setAttachError(null)
    try {
      await evidenceLinksApi.create(orgId, buildTargetPayload(selectedVersionId))
      setShowAttachExisting(false)
      setSuccessMsg(`Evidence document attached to ${targetLabel}.`)
      await loadLinks()
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setAttachError(apiErr || 'Unable to attach document version.')
    } finally {
      setAttaching(false)
    }
  }

  const handleUploadAndAttach = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!uploadTitle.trim() || !uploadFile) {
      setUploadError('Provide a document title and select a valid PDF, JPG, or PNG file.')
      return
    }
    setUploading(true)
    setUploadError(null)
    setUploadProgress(0)
    try {
      const uploaded = await documentsApi.upload(
        orgId,
        { title: uploadTitle.trim(), document_type: uploadType, file: uploadFile },
        setUploadProgress
      )
      await evidenceLinksApi.create(orgId, buildTargetPayload(uploaded.data.version.id))
      setShowUploadModal(false)
      setUploadTitle('')
      setUploadFile(null)
      setUploadProgress(null)
      setSuccessMsg(`Uploaded "${uploaded.data.document.title}" and linked it to ${targetLabel}.`)
      await loadLinks()
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setUploadError(apiErr || 'Document upload or linking failed.')
    } finally {
      setUploading(false)
    }
  }

  return (
    <Card
      title={`Supporting Evidence (${links.length})`}
      subtitle={`Private supporting documents linked to ${targetLabel}`}
      headerAction={
        canEdit ? (
          <div className="flex flex-wrap gap-2">
            <Button size="sm" variant="secondary" onClick={openAttachExisting}>
              Attach Existing
            </Button>
            <Button
              size="sm"
              variant="primary"
              onClick={() => {
                setUploadError(null)
                setUploadTitle('')
                setUploadFile(null)
                setUploadProgress(null)
                setShowUploadModal(true)
              }}
            >
              + Upload Evidence
            </Button>
          </div>
        ) : undefined
      }
    >
      <div className="space-y-3">
        {successMsg && (
          <Alert variant="success" message={successMsg} onDismiss={() => setSuccessMsg(null)} />
        )}
        {error && <Alert variant="danger" message={error} />}

        {loading ? (
          <p className="text-xs text-text-muted">Loading linked evidence...</p>
        ) : links.length === 0 ? (
          <p className="text-sm text-text-muted">
            No private evidence documents are linked to this record yet.
          </p>
        ) : (
          <div className="divide-y divide-border-default border border-border-default rounded-lg overflow-hidden">
            {links.map((link) => {
              const ver = linkToVersionDto(link)
              const scanMeta = getScanStatusMeta(ver.scan_status)
              return (
                <div
                  key={link.id}
                  className="p-3 bg-surface-card flex flex-wrap items-center justify-between gap-3"
                >
                  <div className="space-y-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      {link.document_id ? (
                        <Link
                          to={`${basePath}/documents/${link.document_id}`}
                          className="text-sm font-semibold text-link hover:underline"
                        >
                          {link.document_title || 'Document'}
                        </Link>
                      ) : (
                        <span className="text-sm font-semibold text-text-primary">
                          {link.document_title || 'Document'}
                        </span>
                      )}
                      <Badge label={`v${ver.version_number}`} variant="info" />
                      {link.document_type && (
                        <Badge
                          label={DOCUMENT_TYPE_LABELS[link.document_type] ?? link.document_type}
                          variant="default"
                        />
                      )}
                      <Badge label={scanMeta.label} variant={scanMeta.variant} />
                    </div>
                    <p className="text-xs text-text-secondary">
                      {ver.original_filename} · {formatBytes(ver.size_bytes)} · SHA-256:{' '}
                      <span className="font-mono">{ver.sha256_checksum.slice(0, 12)}…</span>
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    {link.document_id && (
                      <>
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() =>
                            setViewerTarget({
                              documentId: link.document_id!,
                              documentTitle: link.document_title || 'Document',
                              version: ver,
                            })
                          }
                        >
                          View
                        </Button>
                        <Button
                          size="sm"
                          variant="tertiary"
                          onClick={() => triggerAuthorizedDownload(orgId, link.document_id!, ver)}
                        >
                          Download
                        </Button>
                      </>
                    )}
                  </div>
                </div>
              )
            })}
          </div>
        )}
      </div>

      {/* Attach Existing Document Version Modal */}
      <Modal
        isOpen={showAttachExisting}
        onClose={() => setShowAttachExisting(false)}
        title={`Attach Existing Evidence to ${targetLabel}`}
      >
        <form onSubmit={handleAttachExisting} className="space-y-4">
          {attachError && <Alert variant="danger" message={attachError} />}
          {orgDocs.length === 0 ? (
            <p className="text-sm text-text-secondary">
              No uploaded documents found for this organization yet. Use "+ Upload Evidence" instead.
            </p>
          ) : (
            <>
              <Select
                id="attach-doc-select"
                label="Select Document"
                value={selectedDocId}
                onChange={(e) => void handleSelectDocChange(e.target.value)}
                required
              >
                {orgDocs.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.title} ({DOCUMENT_TYPE_LABELS[d.document_type] ?? d.document_type})
                  </option>
                ))}
              </Select>
              <Select
                id="attach-ver-select"
                label="Select Immutable Version"
                value={selectedVersionId}
                onChange={(e) => setSelectedVersionId(e.target.value)}
                required
              >
                {docVersions.map((v) => (
                  <option key={v.id} value={v.id}>
                    v{v.version_number} — {v.original_filename} ({formatBytes(v.size_bytes)})
                  </option>
                ))}
              </Select>
            </>
          )}
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={() => setShowAttachExisting(false)}>
              Cancel
            </Button>
            <Button
              type="submit"
              variant="primary"
              isLoading={attaching}
              loadingText="Attaching..."
              disabled={!selectedVersionId}
            >
              Attach Version
            </Button>
          </div>
        </form>
      </Modal>

      {/* Upload & Attach New Document Modal */}
      <Modal
        isOpen={showUploadModal}
        onClose={() => {
          if (!uploading) setShowUploadModal(false)
        }}
        title={`Upload Evidence for ${targetLabel}`}
      >
        <form onSubmit={handleUploadAndAttach} className="space-y-4">
          {uploadError && <Alert variant="danger" message={uploadError} />}
          <Input
            id="entity-upload-title"
            label="Document Title"
            required
            placeholder="e.g., Signed Grant Sanction Order FY26"
            value={uploadTitle}
            onChange={(e) => setUploadTitle(e.target.value)}
          />
          <Select
            id="entity-upload-type"
            label="Document Type"
            value={uploadType}
            onChange={(e) => setUploadType(e.target.value as DocumentType)}
            required
          >
            {Object.entries(DOCUMENT_TYPE_LABELS).map(([k, label]) => (
              <option key={k} value={k}>
                {label}
              </option>
            ))}
          </Select>
          <FileUpload
            file={uploadFile}
            onFileSelect={setUploadFile}
            onValidationError={(msg) => setUploadError(msg)}
            uploadProgress={uploadProgress}
            isUploading={uploading}
          />
          <div className="flex justify-end gap-2 pt-2">
            <Button
              variant="secondary"
              disabled={uploading}
              onClick={() => setShowUploadModal(false)}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              variant="primary"
              isLoading={uploading}
              loadingText="Uploading..."
              disabled={!uploadFile || !uploadTitle.trim()}
            >
              Upload &amp; Attach
            </Button>
          </div>
        </form>
      </Modal>

      {viewerTarget && (
        <DocumentViewerModal
          isOpen={true}
          onClose={() => setViewerTarget(null)}
          orgId={orgId}
          documentId={viewerTarget.documentId}
          documentTitle={viewerTarget.documentTitle}
          version={viewerTarget.version}
        />
      )}
    </Card>
  )
}
