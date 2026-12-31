import { PageHeader } from '@/components/PageHeader'
import { useEffect, useState } from 'react'
import { useLocation, useParams } from 'react-router-dom'
import {
  documentsApi,
  sourcesApi,
  type DocumentDto,
  type SourceRecordDto,
  type SourceStatus,
} from '@/lib/api'
import { useAuth } from '@/features/auth/AuthContext'
import { canManageNgoFinance, getNgoMemberships } from '@/lib/permissions'
import { Alert } from '@/components/Alert'
import { Button } from '@/components/Button'
import { Card } from '@/components/Card'
import { DataTable, type TableColumn } from '@/components/DataTable'
import { EmptyState } from '@/components/EmptyState'
import { ErrorPanel } from '@/components/ErrorPanel'
import { Input, Select, Textarea } from '@/components/FormField'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import { Modal } from '@/components/Modal'
import { Pagination } from '@/components/Pagination'
import { SourceBadge } from '@/components/SourceBadge'
import { ExternalIntegrationPanel } from '@/components/integrations/ExternalIntegrationPanel'

export function SourcesPage() {
  const { organizationId } = useParams<{ organizationId: string }>()
  const location = useLocation()
  const { user } = useAuth()
  const isReviewerRoute = location.pathname.startsWith('/review/')
  const memberships = getNgoMemberships(user)
  const orgId = organizationId ?? memberships[0]?.organization_id ?? ''
  const canCreate = isReviewerRoute || canManageNgoFinance(user, orgId)

  const allowedStatuses: SourceStatus[] = isReviewerRoute
    ? ['REVIEWED_FOR_CONSISTENCY', 'EXTERNAL_SOURCE_OBSERVED', 'NOT_ASSESSED']
    : ['NGO_SUBMITTED', 'NOT_ASSESSED']

  const [sources, setSources] = useState<SourceRecordDto[]>([])
  const [meta, setMeta] = useState({ page: 1, page_size: 20, total: 0, total_pages: 0 })
  const [statusFilter, setStatusFilter] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  // Add Source Modal
  const [showCreate, setShowCreate] = useState(false)
  const [docs, setDocs] = useState<DocumentDto[]>([])
  const [saving, setSaving] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [form, setForm] = useState({
    source_type: isReviewerRoute ? 'EXTERNAL_PORTAL_OBSERVATION' : 'NGO_ANNUAL_REPORT',
    source_name: '',
    source_url: '',
    document_version_id: '',
    source_status: (isReviewerRoute ? 'EXTERNAL_SOURCE_OBSERVED' : 'NGO_SUBMITTED') as SourceStatus,
    observed_at: new Date().toISOString().slice(0, 16),
    reporting_period_start: '',
    reporting_period_end: '',
    notes: '',
  })

  const loadSources = async (pageOverride?: number) => {
    if (!orgId) return
    setLoading(true)
    setError(null)
    try {
      const res = await sourcesApi.list(orgId, {
        source_status: statusFilter || undefined,
        page: pageOverride ?? meta.page,
        page_size: meta.page_size,
      })
      setSources(res.data)
      if (res.meta) setMeta(res.meta)
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(apiErr || 'Unable to load source provenance records.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadSources(1)
  }, [orgId, statusFilter])

  const openCreateModal = async () => {
    setFormError(null)
    setForm({
      source_type: isReviewerRoute ? 'EXTERNAL_PORTAL_OBSERVATION' : 'NGO_ANNUAL_REPORT',
      source_name: '',
      source_url: '',
      document_version_id: '',
      source_status: isReviewerRoute ? 'EXTERNAL_SOURCE_OBSERVED' : 'NGO_SUBMITTED',
      observed_at: new Date().toISOString().slice(0, 16),
      reporting_period_start: '',
      reporting_period_end: '',
      notes: '',
    })
    setShowCreate(true)
    try {
      const docsRes = await documentsApi.list(orgId, { page_size: 100 })
      setDocs(docsRes.data)
    } catch {
      setDocs([])
    }
  }

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setSaving(true)
    setFormError(null)
    try {
      await sourcesApi.create(orgId, {
        source_type: form.source_type,
        source_name: form.source_name,
        source_url: form.source_url.trim() || null,
        document_version_id: form.document_version_id || null,
        source_status: form.source_status,
        observed_at: new Date(form.observed_at).toISOString(),
        reporting_period_start: form.reporting_period_start
          ? new Date(`${form.reporting_period_start}T00:00:00Z`).toISOString()
          : null,
        reporting_period_end: form.reporting_period_end
          ? new Date(`${form.reporting_period_end}T23:59:59Z`).toISOString()
          : null,
        notes: form.notes.trim() || null,
      })
      setShowCreate(false)
      setSuccessMsg('Provenance source observation recorded.')
      await loadSources(1)
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setFormError(apiErr || 'Unable to save source record.')
    } finally {
      setSaving(false)
    }
  }

  const handleReviewSource = async (
    sourceId: string,
    statusVal: 'verified_match' | 'discrepancy_noted' | 'not_verified'
  ) => {
    try {
      await sourcesApi.review(orgId, sourceId, { human_review_status: statusVal })
      setSuccessMsg(`Source record marked ${statusVal.replace(/_/g, ' ')}.`)
      await loadSources(meta.page)
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(apiErr || 'Unable to update source verification review status.')
    }
  }

  const columns: Array<TableColumn<SourceRecordDto>> = [
    {
      key: 'name',
      header: 'Source, Provenance & Review',
      render: (s) => (
        <div className="space-y-0.5">
          <p className="font-semibold text-text-primary">{s.source_name}</p>
          <p className="text-xs text-text-muted">
            {s.source_type}
            {s.data_origin ? ` · ${s.data_origin}` : ''}
            {s.dataset_identifier ? ` · dataset: ${s.dataset_identifier}` : ''}
            {s.external_record_id ? ` · ref: ${s.external_record_id}` : ''}
          </p>
          {s.license_info && <p className="text-[11px] text-text-muted">License: {s.license_info}</p>}
          {s.notes && <p className="text-xs text-text-secondary">{s.notes}</p>}
          <div className="flex flex-wrap items-center gap-2 pt-1 text-[11px]">
            <span className="text-text-muted">
              Review: <strong>{(s.human_review_status || 'pending_review').replace(/_/g, ' ')}</strong>
            </span>
            {isReviewerRoute && (
              <>
                <button
                  type="button"
                  className="text-link hover:underline"
                  onClick={() => void handleReviewSource(s.id, 'verified_match')}
                >
                  Mark Verified Match
                </button>
                <button
                  type="button"
                  className="text-warning hover:underline"
                  onClick={() => void handleReviewSource(s.id, 'discrepancy_noted')}
                >
                  Note Discrepancy
                </button>
              </>
            )}
          </div>
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Verification Label',
      render: (s) => <SourceBadge status={s.source_status} />,
    },
    {
      key: 'period',
      header: 'Observed & Period',
      render: (s) => (
        <div className="text-xs text-text-secondary space-y-0.5">
          <p>Observed: {new Date(s.observed_at).toLocaleDateString('en-IN')}</p>
          {(s.reporting_period_start || s.reporting_period_end) && (
            <p>
              Period:{' '}
              {s.reporting_period_start
                ? new Date(s.reporting_period_start).toLocaleDateString('en-IN')
                : '—'}{' '}
              →{' '}
              {s.reporting_period_end
                ? new Date(s.reporting_period_end).toLocaleDateString('en-IN')
                : 'Ongoing'}
            </p>
          )}
        </div>
      ),
    },
    {
      key: 'ref',
      header: 'Reference Link',
      render: (s) =>
        s.source_url ? (
          <a
            href={s.source_url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-xs text-link hover:underline break-all"
          >
            {s.source_url}
          </a>
        ) : (
          <span className="text-xs text-text-muted">Private doc / internal</span>
        ),
    },
  ]

  return (
    <div className="page-layout space-y-6">
      <PageHeader className="flex flex-wrap items-start justify-between gap-4 border-b border-border-default pb-4">
        <div>
          <h1 className="text-h1 font-semibold text-text-primary">Source Provenance Registry</h1>
          <p className="text-sm text-text-secondary mt-1">
            Distinguishes NGO-submitted records, reviewer consistency checks, and external source
            observations. Portal observations are not official government certification.
          </p>
        </div>
        {canCreate && (
          <Button variant="primary" onClick={() => void openCreateModal()}>
            + Record Source Observation
          </Button>
        )}
      </PageHeader>

      {successMsg && (
        <Alert variant="success" message={successMsg} onDismiss={() => setSuccessMsg(null)} />
      )}
      {error && <ErrorPanel message={error} />}

      <Card>
        <div className="max-w-xs">
          <Select
            id="source-status-filter"
            label="Filter by Provenance Status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">All statuses</option>
            <option value="NGO_SUBMITTED">NGO submitted</option>
            <option value="REVIEWED_FOR_CONSISTENCY">Reviewed for consistency</option>
            <option value="EXTERNAL_SOURCE_OBSERVED">External source observed</option>
            <option value="NOT_ASSESSED">Not assessed</option>
          </Select>
        </div>
      </Card>

      {loading ? (
        <LoadingSkeleton className="h-56 w-full" />
      ) : error && sources.length === 0 ? null : sources.length === 0 ? (
        <Card>
          <EmptyState
            title="No Source Provenance Records"
            description="Record provenance references linking disclosures or private versions to source observations."
          />
          {canCreate && (
            <div className="flex justify-center pb-4">
              <Button variant="primary" onClick={() => void openCreateModal()}>
                Record Source Observation
              </Button>
            </div>
          )}
        </Card>
      ) : (
        <div className="space-y-4">
          <DataTable
            caption="Organization Provenance Sources"
            columns={columns}
            rows={sources}
            keyExtractor={(s) => s.id}
            emptyMessage="No source records match the filter."
          />
          <Pagination
            page={meta.page}
            pageSize={meta.page_size}
            total={meta.total}
            totalPages={meta.total_pages}
            onPageChange={(p) => void loadSources(p)}
          />
        </div>
      )}

      {orgId && (
        <ExternalIntegrationPanel
          orgId={orgId}
          canRegisterRef={!isReviewerRoute && canManageNgoFinance(user, orgId)}
          canTriggerSync={canCreate}
          onSyncCompleted={() => void loadSources(1)}
        />
      )}

      <Modal
        isOpen={showCreate}
        onClose={() => setShowCreate(false)}
        title="Record Source Provenance Observation"
        description={
          isReviewerRoute
            ? 'Reviewers may record consistency reviews or external portal observations.'
            : 'NGO members may record NGO-submitted or Not assessed sources. Consistency/external verification statuses require reviewer authorization.'
        }
        maxWidthClass="max-w-xl"
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          {formError && <Alert variant="danger" message={formError} />}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Input
              id="src-type"
              label="Source Type"
              required
              placeholder="e.g., NGO_ANNUAL_REPORT"
              value={form.source_type}
              onChange={(e) => setForm({ ...form, source_type: e.target.value })}
            />
            <Select
              id="src-status"
              label="Source Status"
              value={form.source_status}
              onChange={(e) => setForm({ ...form, source_status: e.target.value as SourceStatus })}
            >
              {allowedStatuses.map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </Select>
          </div>
          <Input
            id="src-name"
            label="Source Name"
            required
            placeholder="e.g., MCA / NGO Darpan Portal Observation (FY 2025-26)"
            value={form.source_name}
            onChange={(e) => setForm({ ...form, source_name: e.target.value })}
          />
          <Input
            id="src-url"
            label="External Reference URL (optional)"
            type="url"
            placeholder="https://example.org/reference"
            value={form.source_url}
            onChange={(e) => setForm({ ...form, source_url: e.target.value })}
          />
          <Select
            id="src-doc-ver"
            label="Linked Document Version (optional)"
            value={form.document_version_id}
            onChange={(e) => setForm({ ...form, document_version_id: e.target.value })}
          >
            <option value="">None / External reference only</option>
            {docs
              .filter((d) => d.latest_version)
              .map((d) => (
                <option key={d.latest_version!.id} value={d.latest_version!.id}>
                  {d.title} (v{d.latest_version!.version_number} · {d.latest_version!.original_filename})
                </option>
              ))}
          </Select>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <Input
              id="src-observed"
              label="Observed At"
              type="datetime-local"
              required
              value={form.observed_at}
              onChange={(e) => setForm({ ...form, observed_at: e.target.value })}
            />
            <Input
              id="src-start"
              label="Period Start"
              type="date"
              value={form.reporting_period_start}
              onChange={(e) => setForm({ ...form, reporting_period_start: e.target.value })}
            />
            <Input
              id="src-end"
              label="Period End"
              type="date"
              value={form.reporting_period_end}
              onChange={(e) => setForm({ ...form, reporting_period_end: e.target.value })}
            />
          </div>
          <Textarea
            id="src-notes"
            label="Notes (optional)"
            value={form.notes}
            onChange={(e) => setForm({ ...form, notes: e.target.value })}
          />
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" onClick={() => setShowCreate(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" isLoading={saving} loadingText="Saving...">
              Record Observation
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
