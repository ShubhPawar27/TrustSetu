import { PageHeader } from '@/components/PageHeader'
import { useEffect, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import {
  DOCUMENT_TYPE_LABELS,
  documentsApi,
  formatBytes,
  type DocumentDto,
  type DocumentType,
  type DocumentVersionDto,
} from '@/lib/api'
import { useAuth } from '@/features/auth/AuthContext'
import { canManageNgoFinance, getNgoMemberships } from '@/lib/permissions'
import { Alert } from '@/components/Alert'
import { Badge } from '@/components/Badge'
import { Button } from '@/components/Button'
import { Card } from '@/components/Card'
import { DataTable, type TableColumn } from '@/components/DataTable'
import {
  DocumentViewerModal,
  getScanStatusMeta,
  triggerAuthorizedDownload,
} from '@/components/DocumentViewerModal'
import { EmptyState } from '@/components/EmptyState'
import { ErrorPanel } from '@/components/ErrorPanel'
import { FileUpload } from '@/components/FileUpload'
import { Input, Select } from '@/components/FormField'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import { Modal } from '@/components/Modal'
import { Pagination } from '@/components/Pagination'

export function DocumentsPage() {
  const { organizationId } = useParams<{ organizationId: string }>()
  const location = useLocation()
  const { user } = useAuth()
  const isReviewerRoute = location.pathname.startsWith('/review/')
  const memberships = getNgoMemberships(user)
  const orgId = organizationId ?? memberships[0]?.organization_id ?? ''
  const basePath = isReviewerRoute ? `/review/organizations/${orgId}` : `/dashboard/${orgId}`
  const canUpload = !isReviewerRoute && canManageNgoFinance(user, orgId)

  const [docs, setDocs] = useState<DocumentDto[]>([])
  const [meta, setMeta] = useState({ page: 1, page_size: 20, total: 0, total_pages: 0 })
  const [search, setSearch] = useState('')
  const [docTypeFilter, setDocTypeFilter] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  // Upload Modal
  const [showUpload, setShowUpload] = useState(false)
  const [uploadTitle, setUploadTitle] = useState('')
  const [uploadType, setUploadType] = useState<DocumentType>('registration')
  const [uploadFile, setUploadFile] = useState<File | null>(null)
  const [uploadProgress, setUploadProgress] = useState<number | null>(null)
  const [uploading, setUploading] = useState(false)
  const [uploadError, setUploadError] = useState<string | null>(null)

  // Preview Modal
  const [viewerTarget, setViewerTarget] = useState<{
    documentId: string
    documentTitle: string
    version: DocumentVersionDto
  } | null>(null)

  const loadDocuments = async (pageOverride?: number) => {
    if (!orgId) return
    setLoading(true)
    setError(null)
    try {
      const res = await documentsApi.list(orgId, {
        search: search.trim() || undefined,
        document_type: docTypeFilter || undefined,
        page: pageOverride ?? meta.page,
        page_size: meta.page_size,
      })
      setDocs(res.data)
      if (res.meta) setMeta(res.meta)
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(apiErr || 'Unable to load private documents.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadDocuments(1)
  }, [orgId, docTypeFilter])

  const handleUploadSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!uploadTitle.trim() || !uploadFile) {
      setUploadError('Please enter a document title and choose a PDF, JPG, or PNG file.')
      return
    }
    setUploading(true)
    setUploadError(null)
    setUploadProgress(0)
    try {
      const res = await documentsApi.upload(
        orgId,
        { title: uploadTitle.trim(), document_type: uploadType, file: uploadFile },
        setUploadProgress
      )
      setShowUpload(false)
      setUploadTitle('')
      setUploadFile(null)
      setUploadProgress(null)
      setSuccessMsg(
        `Uploaded "${res.data.document.title}" (v${res.data.version.version_number}) to private storage.`
      )
      await loadDocuments(1)
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setUploadError(apiErr || 'Upload failed. Check file format/size and retry.')
    } finally {
      setUploading(false)
    }
  }

  const columns: Array<TableColumn<DocumentDto>> = [
    {
      key: 'title',
      header: 'Document',
      render: (d) => (
        <div>
          <div className="flex flex-wrap items-center gap-1.5">
            <Link to={`${basePath}/documents/${d.id}`} className="font-semibold text-link hover:underline">
              {d.title}
            </Link>
            {d.is_synthetic_demo && <Badge label="SYNTHETIC DEMO" variant="warning" />}
          </div>
          <p className="text-xs text-text-muted mt-0.5">
            {DOCUMENT_TYPE_LABELS[d.document_type] ?? d.document_type}
          </p>
        </div>
      ),
    },
    {
      key: 'latest',
      header: 'Latest Version',
      render: (d) =>
        d.latest_version ? (
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-1.5">
              <Badge label={`v${d.latest_version.version_number}`} variant="info" />
              <span className="text-xs text-text-primary">{d.latest_version.original_filename}</span>
            </div>
            <p className="text-[11px] text-text-muted">
              {formatBytes(d.latest_version.size_bytes)} · {d.latest_version.mime_type}
            </p>
          </div>
        ) : (
          <span className="text-xs text-text-muted">No versions</span>
        ),
    },
    {
      key: 'integrity',
      header: 'Checksum & Screening',
      render: (d) => {
        if (!d.latest_version) return '—'
        const scanMeta = getScanStatusMeta(d.latest_version.scan_status)
        return (
          <div className="space-y-1">
            <Badge label={scanMeta.label} variant={scanMeta.variant} />
            <p className="text-[11px] font-mono text-text-muted">
              SHA-256: {d.latest_version.sha256_checksum.slice(0, 12)}…
            </p>
          </div>
        )
      },
    },
    {
      key: 'links',
      header: 'Links & History',
      render: (d) => (
        <div className="text-xs text-text-secondary">
          <p>{d.version_count} version(s)</p>
          <p>{d.evidence_link_count} linked record(s)</p>
        </div>
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      align: 'right',
      render: (d) => (
        <div className="flex flex-wrap justify-end gap-2">
          {d.latest_version && (
            <>
              <Button
                size="sm"
                variant="secondary"
                onClick={() =>
                  setViewerTarget({
                    documentId: d.id,
                    documentTitle: d.title,
                    version: d.latest_version!,
                  })
                }
              >
                View
              </Button>
              <Button
                size="sm"
                variant="tertiary"
                onClick={() => triggerAuthorizedDownload(orgId, d.id, d.latest_version!)}
              >
                Download
              </Button>
            </>
          )}
          <Link
            to={`${basePath}/documents/${d.id}`}
            className="inline-flex items-center px-2.5 py-1.5 text-xs font-medium text-link hover:underline"
          >
            History →
          </Link>
        </div>
      ),
    },
  ]

  return (
    <div className="page-layout space-y-6">
      <PageHeader className="flex flex-wrap items-start justify-between gap-4 border-b border-border-default pb-4">
        <div>
          <h1 className="text-h1 font-semibold text-text-primary">Private Documents &amp; Evidence</h1>
          <p className="text-sm text-text-secondary mt-1">
            Authorized private evidence files with immutable version history and SHA-256 integrity
            metadata. Never automatically published on JANVISHWAS.
          </p>
        </div>
        {canUpload && (
          <Button
            variant="primary"
            onClick={() => {
              setUploadError(null)
              setUploadTitle('')
              setUploadFile(null)
              setUploadProgress(null)
              setShowUpload(true)
            }}
          >
            + Upload Document
          </Button>
        )}
      </PageHeader>

      {successMsg && (
        <Alert variant="success" message={successMsg} onDismiss={() => setSuccessMsg(null)} />
      )}
      {error && <ErrorPanel message={error} />}

      <Card>
        <form
          onSubmit={(e) => {
            e.preventDefault()
            void loadDocuments(1)
          }}
          className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 items-end"
        >
          <div className="md:col-span-2">
            <Input
              id="doc-search-input"
              label="Search Documents"
              placeholder="Search by document title or filename..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <Select
            id="doc-type-filter"
            label="Document Type"
            value={docTypeFilter}
            onChange={(e) => setDocTypeFilter(e.target.value)}
          >
            <option value="">All document types</option>
            {Object.entries(DOCUMENT_TYPE_LABELS).map(([k, label]) => (
              <option key={k} value={k}>
                {label}
              </option>
            ))}
          </Select>
          <div className="flex gap-2">
            <Button type="submit" variant="secondary">
              Search
            </Button>
            {(search || docTypeFilter) && (
              <Button
                variant="tertiary"
                onClick={() => {
                  setSearch('')
                  setDocTypeFilter('')
                }}
              >
                Reset
              </Button>
            )}
          </div>
        </form>
      </Card>

      {loading ? (
        <LoadingSkeleton className="h-64 w-full" />
      ) : error && docs.length === 0 ? null : docs.length === 0 ? (
        <Card>
          <EmptyState
            title="No Private Documents Found"
            description={
              canUpload
                ? 'Upload registration certificates, grant sanction agreements, vouchers, or project evidence.'
                : 'No evidence documents are currently accessible within your assignment scope.'
            }
          />
          {canUpload && (
            <div className="flex justify-center pb-4">
              <Button variant="primary" onClick={() => setShowUpload(true)}>
                Upload First Document
              </Button>
            </div>
          )}
        </Card>
      ) : (
        <div className="space-y-4">
          <DataTable
            caption="Private Organization Documents"
            columns={columns}
            rows={docs}
            keyExtractor={(d) => d.id}
            emptyMessage="No documents match your filter criteria."
          />
          <Pagination
            page={meta.page}
            pageSize={meta.page_size}
            total={meta.total}
            totalPages={meta.total_pages}
            onPageChange={(p) => void loadDocuments(p)}
          />
        </div>
      )}

      {/* Upload Modal */}
      <Modal
        isOpen={showUpload}
        onClose={() => {
          if (!uploading) setShowUpload(false)
        }}
        title="Upload Private Document"
        description="Files are stored strictly in private object storage and accessible only to authorized organization members and scoped reviewers."
      >
        <form onSubmit={handleUploadSubmit} className="space-y-4">
          {uploadError && <Alert variant="danger" message={uploadError} />}
          <Input
            id="upload-doc-title"
            label="Document Title"
            required
            placeholder="e.g., Audited Utilization Certificate FY 2025-26"
            value={uploadTitle}
            onChange={(e) => setUploadTitle(e.target.value)}
          />
          <Select
            id="upload-doc-type"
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
              onClick={() => setShowUpload(false)}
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
              Upload Document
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
    </div>
  )
}
