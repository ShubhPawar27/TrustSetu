import { PageHeader } from '@/components/PageHeader'
import { useEffect, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import {
  DOCUMENT_TYPE_LABELS,
  documentsApi,
  evidenceLinksApi,
  formatBytes,
  grantsApi,
  projectsApi,
  sourcesApi,
  type DocumentDetailDto,
  type DocumentVersionDto,
  type GrantDto,
  type ProjectDto,
  type SourceStatus,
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
import { ErrorPanel } from '@/components/ErrorPanel'
import { FileUpload } from '@/components/FileUpload'
import { Input, Select, Textarea } from '@/components/FormField'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import { Modal } from '@/components/Modal'
import { ProofExtractPanel } from '@/components/ProofExtractPanel'
import { SourceBadge } from '@/components/SourceBadge'

export function DocumentDetailPage() {
  const { organizationId, documentId } = useParams<{
    organizationId: string
    documentId: string
  }>()
  const location = useLocation()
  const { user } = useAuth()
  const isReviewerRoute = location.pathname.startsWith('/review/')
  const memberships = getNgoMemberships(user)
  const orgId = organizationId ?? memberships[0]?.organization_id ?? ''
  const basePath = isReviewerRoute ? `/review/organizations/${orgId}` : `/dashboard/${orgId}`
  const canEdit = !isReviewerRoute && canManageNgoFinance(user, orgId)

  const [detail, setDetail] = useState<DocumentDetailDto | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  // Viewer Modal
  const [viewerVersion, setViewerVersion] = useState<DocumentVersionDto | null>(null)

  // Replacement Upload Modal
  const [showReplace, setShowReplace] = useState(false)
  const [replaceFile, setReplaceFile] = useState<File | null>(null)
  const [replaceProgress, setReplaceProgress] = useState<number | null>(null)
  const [replacing, setReplacing] = useState(false)
  const [replaceError, setReplaceError] = useState<string | null>(null)

  // Link Version Modal
  const [linkVersion, setLinkVersion] = useState<DocumentVersionDto | null>(null)
  const [linkTargetType, setLinkTargetType] = useState<'project' | 'grant'>('grant')
  const [linkTargetId, setLinkTargetId] = useState('')
  const [grants, setGrants] = useState<GrantDto[]>([])
  const [projects, setProjects] = useState<ProjectDto[]>([])
  const [linking, setLinking] = useState(false)
  const [linkError, setLinkError] = useState<string | null>(null)

  // Add Source Observation Modal
  const [sourceVersion, setSourceVersion] = useState<DocumentVersionDto | null>(null)
  const [sourceForm, setSourceForm] = useState({
    source_type: 'NGO_SUBMITTED_RECORD',
    source_name: '',
    source_url: '',
    source_status: 'NGO_SUBMITTED' as SourceStatus,
    observed_at: new Date().toISOString().slice(0, 16),
    notes: '',
  })
  const [savingSource, setSavingSource] = useState(false)
  const [sourceError, setSourceError] = useState<string | null>(null)

  const loadDetail = async () => {
    if (!orgId || !documentId) return
    setLoading(true)
    setError(null)
    try {
      const res = await documentsApi.get(orgId, documentId)
      setDetail(res.data)
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(apiErr || 'Unable to load document details.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadDetail()
  }, [orgId, documentId])

  const openLinkModal = async (ver: DocumentVersionDto) => {
    setLinkVersion(ver)
    setLinkError(null)
    try {
      const [gRes, pRes] = await Promise.all([
        grantsApi.list(orgId, { page_size: 100 }),
        projectsApi.list(orgId, { page_size: 100 }),
      ])
      setGrants(gRes.data)
      setProjects(pRes.data)
      if (gRes.data.length > 0) {
        setLinkTargetType('grant')
        setLinkTargetId(gRes.data[0].id)
      } else if (pRes.data.length > 0) {
        setLinkTargetType('project')
        setLinkTargetId(pRes.data[0].id)
      } else {
        setLinkTargetId('')
      }
    } catch {
      setLinkError('Unable to load grants and projects for linking.')
    }
  }

  const handleReplaceSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!documentId || !replaceFile) return
    setReplacing(true)
    setReplaceError(null)
    setReplaceProgress(0)
    try {
      const res = await documentsApi.uploadVersion(orgId, documentId, replaceFile, setReplaceProgress)
      setShowReplace(false)
      setReplaceFile(null)
      setReplaceProgress(null)
      setSuccessMsg(
        `Uploaded replacement version v${res.data.version_number}. All earlier versions remain preserved.`
      )
      await loadDetail()
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setReplaceError(apiErr || 'Failed to upload replacement version.')
    } finally {
      setReplacing(false)
    }
  }

  const handleLinkSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!linkVersion || !linkTargetId) return
    setLinking(true)
    setLinkError(null)
    try {
      await evidenceLinksApi.create(
        orgId,
        linkTargetType === 'grant'
          ? { document_version_id: linkVersion.id, grant_id: linkTargetId }
          : { document_version_id: linkVersion.id, project_id: linkTargetId }
      )
      setLinkVersion(null)
      setSuccessMsg(`Linked version v${linkVersion.version_number} to ${linkTargetType}.`)
      await loadDetail()
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setLinkError(apiErr || 'Unable to create evidence link.')
    } finally {
      setLinking(false)
    }
  }

  const handleSourceSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!sourceVersion) return
    setSavingSource(true)
    setSourceError(null)
    try {
      await sourcesApi.create(orgId, {
        source_type: sourceForm.source_type,
        source_name: sourceForm.source_name,
        source_url: sourceForm.source_url.trim() || null,
        document_version_id: sourceVersion.id,
        source_status: sourceForm.source_status,
        observed_at: new Date(sourceForm.observed_at).toISOString(),
        notes: sourceForm.notes.trim() || null,
      })
      setSourceVersion(null)
      setSuccessMsg(`Recorded source provenance for v${sourceVersion.version_number}.`)
      await loadDetail()
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setSourceError(apiErr || 'Unable to record source provenance.')
    } finally {
      setSavingSource(false)
    }
  }

  if (loading) return <div className="page-layout"><LoadingSkeleton className="h-64 w-full" /></div>
  if (error || !detail) {
    return (
      <div className="page-layout space-y-3">
        <ErrorPanel message={error || 'Document not found.'} />
        <Button variant="secondary" size="sm" onClick={() => void loadDetail()}>
          Retry
        </Button>
      </div>
    )
  }

  const { document: doc, versions, evidence_links: links, sources } = detail
  const latestVersionId = versions[0]?.id
  const allowedStatuses: SourceStatus[] = isReviewerRoute
    ? ['REVIEWED_FOR_CONSISTENCY', 'EXTERNAL_SOURCE_OBSERVED', 'NOT_ASSESSED']
    : ['NGO_SUBMITTED', 'NOT_ASSESSED']

  const versionColumns: Array<TableColumn<DocumentVersionDto>> = [
    {
      key: 'version',
      header: 'Version',
      render: (v) => {
        const isLatest = v.id === latestVersionId
        return (
          <div className="flex items-center gap-1.5">
            <Badge label={`v${v.version_number}`} variant={isLatest ? 'success' : 'default'} />
            {isLatest && <span className="text-[11px] font-medium text-success">Latest</span>}
          </div>
        )
      },
    },
    {
      key: 'filename',
      header: 'File & Integrity Checksum',
      render: (v) => (
        <div className="space-y-0.5">
          <p className="font-medium text-text-primary">{v.original_filename}</p>
          <p className="text-xs text-text-secondary">
            {formatBytes(v.size_bytes)} · {v.mime_type}
          </p>
          <p className="text-[11px] font-mono text-text-muted break-all">
            SHA-256: {v.sha256_checksum}
          </p>
        </div>
      ),
    },
    {
      key: 'scan',
      header: 'Screening & Upload Time',
      render: (v) => {
        const scanMeta = getScanStatusMeta(v.scan_status)
        return (
          <div className="space-y-1">
            <Badge label={scanMeta.label} variant={scanMeta.variant} />
            <p className="text-xs text-text-muted">
              Uploaded {new Date(v.uploaded_at).toLocaleString('en-IN')}
            </p>
          </div>
        )
      },
    },
    {
      key: 'actions',
      header: 'Actions',
      align: 'right',
      render: (v) => (
        <div className="flex flex-wrap justify-end gap-2">
          <Button size="sm" variant="secondary" onClick={() => setViewerVersion(v)}>
            View
          </Button>
          <Button
            size="sm"
            variant="tertiary"
            onClick={() => triggerAuthorizedDownload(orgId, doc.id, v)}
          >
            Download
          </Button>
          {canEdit && (
            <Button size="sm" variant="secondary" onClick={() => void openLinkModal(v)}>
              Link Record
            </Button>
          )}
          <Button
            size="sm"
            variant="tertiary"
            onClick={() => {
              setSourceError(null)
              setSourceForm({
                source_type: isReviewerRoute ? 'EXTERNAL_PORTAL_OBSERVATION' : 'NGO_SUBMITTED_RECORD',
                source_name: `${doc.title} (v${v.version_number})`,
                source_url: '',
                source_status: isReviewerRoute ? 'REVIEWED_FOR_CONSISTENCY' : 'NGO_SUBMITTED',
                observed_at: new Date().toISOString().slice(0, 16),
                notes: '',
              })
              setSourceVersion(v)
            }}
          >
            + Source
          </Button>
        </div>
      ),
    },
  ]

  return (
    <div className="page-layout space-y-6">
      <PageHeader className="flex flex-wrap items-start justify-between gap-4 border-b border-border-default pb-4">
        <div>
          <Link to={`${basePath}/documents`} className="text-xs font-medium text-link hover:underline">
            ← All Documents
          </Link>
          <div className="flex flex-wrap items-center gap-3 mt-1">
            <h1 className="text-h1 font-semibold text-text-primary">{doc.title}</h1>
            <Badge label={DOCUMENT_TYPE_LABELS[doc.document_type] ?? doc.document_type} variant="info" />
          </div>
          <p className="text-xs text-text-muted mt-1">
            Created {new Date(doc.created_at).toLocaleString('en-IN')} · {versions.length} immutable
            version(s) · SHA-256 is integrity metadata only (not proof of authenticity)
          </p>
        </div>
        {canEdit && (
          <Button
            variant="primary"
            onClick={() => {
              setReplaceError(null)
              setReplaceFile(null)
              setReplaceProgress(null)
              setShowReplace(true)
            }}
          >
            + Upload Replacement Version
          </Button>
        )}
      </PageHeader>

      {successMsg && (
        <Alert variant="success" message={successMsg} onDismiss={() => setSuccessMsg(null)} />
      )}

      <Card
        title="Immutable Version History"
        subtitle="Uploading a replacement preserves all prior versions and their SHA-256 checksums intact."
      >
        <DataTable
          caption="Document Versions"
          columns={versionColumns}
          rows={versions}
          keyExtractor={(v) => v.id}
          emptyMessage="No versions found."
        />
      </Card>

      {versions.length > 0 && (
        <ProofExtractPanel
          orgId={orgId}
          documentId={doc.id}
          version={versions[0]}
          canEdit={canEdit}
          basePath={basePath}
        />
      )}

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card
          title={`Linked Operational Records (${links.length})`}
          subtitle="Entities backed by versions of this document"
        >
          {links.length === 0 ? (
            <p className="text-sm text-text-muted">No grants, projects, or receipts linked yet.</p>
          ) : (
            <ul className="divide-y divide-border-default">
              {links.map((l) => (
                <li key={l.id} className="py-2.5 flex items-center justify-between gap-2 text-sm">
                  <div>
                    <Badge label={l.target_type.toUpperCase()} variant="default" />{' '}
                    <span className="font-medium text-text-primary ml-1">
                      {l.target_label || l.target_id}
                    </span>
                  </div>
                  <Badge label={`v${l.version_number ?? 1}`} variant="info" />
                </li>
              ))}
            </ul>
          )}
        </Card>

        <Card
          title={`Source Provenance Observations (${sources.length})`}
          subtitle="An observation record is not official government certification."
        >
          {sources.length === 0 ? (
            <p className="text-sm text-text-muted">No provenance observations recorded for this document.</p>
          ) : (
            <ul className="divide-y divide-border-default">
              {sources.map((s) => (
                <li key={s.id} className="py-2.5 space-y-1 text-sm">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-medium text-text-primary">{s.source_name}</span>
                    <SourceBadge status={s.source_status} />
                  </div>
                  <p className="text-xs text-text-secondary">
                    {s.source_type} · Observed {new Date(s.observed_at).toLocaleDateString('en-IN')}
                  </p>
                  {s.source_url && (
                    <a
                      href={s.source_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="text-xs text-link hover:underline break-all"
                    >
                      {s.source_url}
                    </a>
                  )}
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      {/* Replacement Version Upload Modal */}
      <Modal
        isOpen={showReplace}
        onClose={() => {
          if (!replacing) setShowReplace(false)
        }}
        title="Upload Replacement Document Version"
        description="Creates an immutable new version number while preserving earlier versions."
      >
        <form onSubmit={handleReplaceSubmit} className="space-y-4">
          {replaceError && <Alert variant="danger" message={replaceError} />}
          <FileUpload
            file={replaceFile}
            onFileSelect={setReplaceFile}
            onValidationError={(msg) => setReplaceError(msg)}
            uploadProgress={replaceProgress}
            isUploading={replacing}
          />
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" disabled={replacing} onClick={() => setShowReplace(false)}>
              Cancel
            </Button>
            <Button
              type="submit"
              variant="primary"
              isLoading={replacing}
              loadingText="Uploading..."
              disabled={!replaceFile}
            >
              Create New Version
            </Button>
          </div>
        </form>
      </Modal>

      {/* Link Version Modal */}
      <Modal
        isOpen={Boolean(linkVersion)}
        onClose={() => setLinkVersion(null)}
        title={linkVersion ? `Link Version v${linkVersion.version_number}` : 'Link Version'}
      >
        <form onSubmit={handleLinkSubmit} className="space-y-4">
          {linkError && <Alert variant="danger" message={linkError} />}
          <Select
            id="link-target-type"
            label="Record Type"
            value={linkTargetType}
            onChange={(e) => {
              const nextType = e.target.value as 'project' | 'grant'
              setLinkTargetType(nextType)
              setLinkTargetId(
                nextType === 'grant' ? grants[0]?.id ?? '' : projects[0]?.id ?? ''
              )
            }}
          >
            <option value="grant">Grant</option>
            <option value="project">Project</option>
          </Select>
          <Select
            id="link-target-id"
            label={linkTargetType === 'grant' ? 'Select Grant' : 'Select Project'}
            value={linkTargetId}
            onChange={(e) => setLinkTargetId(e.target.value)}
            required
          >
            {linkTargetType === 'grant'
              ? grants.map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.grant_name} ({g.funding_source})
                  </option>
                ))
              : projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name} ({p.sector})
                  </option>
                ))}
          </Select>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={() => setLinkVersion(null)}>
              Cancel
            </Button>
            <Button
              type="submit"
              variant="primary"
              isLoading={linking}
              loadingText="Linking..."
              disabled={!linkTargetId}
            >
              Link Evidence
            </Button>
          </div>
        </form>
      </Modal>

      {/* Source Observation Modal */}
      <Modal
        isOpen={Boolean(sourceVersion)}
        onClose={() => setSourceVersion(null)}
        title="Record Source Provenance"
        description="External source references must be public http/https URLs. An observation does not equal official certification."
      >
        <form onSubmit={handleSourceSubmit} className="space-y-4">
          {sourceError && <Alert variant="danger" message={sourceError} />}
          <Input
            id="doc-src-type"
            label="Source Type"
            required
            value={sourceForm.source_type}
            onChange={(e) => setSourceForm({ ...sourceForm, source_type: e.target.value })}
          />
          <Input
            id="doc-src-name"
            label="Source Name"
            required
            value={sourceForm.source_name}
            onChange={(e) => setSourceForm({ ...sourceForm, source_name: e.target.value })}
          />
          <Select
            id="doc-src-status"
            label="Source Status"
            value={sourceForm.source_status}
            onChange={(e) =>
              setSourceForm({ ...sourceForm, source_status: e.target.value as SourceStatus })
            }
          >
            {allowedStatuses.map((st) => (
              <option key={st} value={st}>
                {st}
              </option>
            ))}
          </Select>
          <Input
            id="doc-src-url"
            label="Reference URL (optional)"
            type="url"
            placeholder="https://example.org/registry/entry"
            value={sourceForm.source_url}
            onChange={(e) => setSourceForm({ ...sourceForm, source_url: e.target.value })}
          />
          <Input
            id="doc-src-observed"
            label="Observed At"
            type="datetime-local"
            required
            value={sourceForm.observed_at}
            onChange={(e) => setSourceForm({ ...sourceForm, observed_at: e.target.value })}
          />
          <Textarea
            id="doc-src-notes"
            label="Provenance Notes (optional)"
            value={sourceForm.notes}
            onChange={(e) => setSourceForm({ ...sourceForm, notes: e.target.value })}
          />
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={() => setSourceVersion(null)}>
              Cancel
            </Button>
            <Button
              type="submit"
              variant="primary"
              isLoading={savingSource}
              loadingText="Recording..."
            >
              Save Source Record
            </Button>
          </div>
        </form>
      </Modal>

      {viewerVersion && (
        <DocumentViewerModal
          isOpen={true}
          onClose={() => setViewerVersion(null)}
          orgId={orgId}
          documentId={doc.id}
          documentTitle={doc.title}
          version={viewerVersion}
        />
      )}
    </div>
  )
}
