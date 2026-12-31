import { Modal } from '@/components/Modal'
import { PageHeader } from '@/components/PageHeader'
import { useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  disclosuresApi,
  type CreateDisclosureParams,
  type DisclosureStatus,
} from '@/lib/api'
import { useAuth } from '@/features/auth/AuthContext'
import { getNgoMemberships, isNgoAdmin } from '@/lib/permissions'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import { ErrorPanel } from '@/components/ErrorPanel'
import { EmptyState } from '@/components/EmptyState'
import { DisclosureStatusBadge } from '@/components/DisclosureStatusBadge'
import { SourceBadge } from '@/components/SourceBadge'

const STATUS_OPTIONS: Array<{ value: '' | DisclosureStatus; label: string }> = [
  { value: '', label: 'All statuses' },
  { value: 'draft', label: 'Draft' },
  { value: 'submitted', label: 'Submitted' },
  { value: 'returned', label: 'Returned for Correction' },
  { value: 'published', label: 'Published' },
  { value: 'superseded', label: 'Superseded' },
  { value: 'retracted', label: 'Retracted' },
]

export function DisclosuresPage() {
  const { organizationId } = useParams<{ organizationId: string }>()
  const { user } = useAuth()
  const navigate = useNavigate()
  const queryClient = useQueryClient()

  const memberships = getNgoMemberships(user)
  const activeOrgId = organizationId ?? memberships[0]?.organization_id ?? ''
  const isAdmin = isNgoAdmin(user, activeOrgId)

  const [statusFilter, setStatusFilter] = useState<'' | DisclosureStatus>('')
  const [showCreateModal, setShowCreateModal] = useState(false)
  const [form, setForm] = useState<CreateDisclosureParams>({
    public_name: '',
    public_state: '',
    public_district: '',
    public_sector: '',
    public_description: '',
    reporting_period_start: '',
    reporting_period_end: '',
  })
  const [formError, setFormError] = useState<string | null>(null)

  const listQuery = useQuery({
    queryKey: ['disclosures', activeOrgId, statusFilter],
    queryFn: () =>
      disclosuresApi.list(activeOrgId, {
        status: statusFilter || undefined,
        page: 1,
        page_size: 50,
      }),
    enabled: !!activeOrgId,
  })

  const factsQuery = useQuery({
    queryKey: ['disclosures-eligible-facts', activeOrgId],
    queryFn: () => disclosuresApi.getEligibleFacts(activeOrgId),
    enabled: !!activeOrgId && showCreateModal,
  })

  const createMutation = useMutation({
    mutationFn: (payload: CreateDisclosureParams) => disclosuresApi.create(activeOrgId, payload),
    onSuccess: (res) => {
      queryClient.invalidateQueries({ queryKey: ['disclosures', activeOrgId] })
      setShowCreateModal(false)
      setFormError(null)
      navigate(`/dashboard/${activeOrgId}/disclosures/${res.data.id}`)
    },
    onError: (err: any) => {
      setFormError(
        err?.response?.data?.error?.message ??
          err?.response?.data?.detail ??
          'Failed to create disclosure draft.'
      )
    },
  })

  function openCreateModal() {
    setFormError(null)
    const defaults = factsQuery.data?.data?.organization_defaults
    setForm({
      public_name: defaults?.public_name ?? '',
      public_state: defaults?.public_state ?? '',
      public_district: defaults?.public_district ?? '',
      public_sector: defaults?.public_sector ?? '',
      public_description: defaults?.public_description ?? '',
      reporting_period_start: '',
      reporting_period_end: '',
    })
    setShowCreateModal(true)
  }

  function handleCreateSubmit(e: React.FormEvent) {
    e.preventDefault()
    setFormError(null)
    createMutation.mutate({
      public_name: form.public_name?.trim() || undefined,
      public_state: form.public_state?.trim() || undefined,
      public_district: form.public_district?.trim() || undefined,
      public_sector: form.public_sector?.trim() || undefined,
      public_description: form.public_description?.trim() || undefined,
      reporting_period_start: form.reporting_period_start || undefined,
      reporting_period_end: form.reporting_period_end || undefined,
    })
  }

  if (!activeOrgId) {
    return <ErrorPanel message="No active organization selected." />
  }

  const disclosures = listQuery.data?.data ?? []

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <PageHeader>
          <h1 className="text-h1 font-semibold text-text-primary">Public Disclosures</h1>
          <p className="mt-1 text-sm text-text-secondary">
            Prepare, preview, and submit approved transparency snapshots for JANVISHWAS public
            discovery. Drafts and private ledgers never appear publicly without moderator approval.
          </p>
        </PageHeader>
        {isAdmin && (
          <button
            type="button"
            onClick={openCreateModal}
            className="px-4 py-2 rounded-md bg-brand-primary text-white text-sm font-medium hover:bg-brand-primary/90 transition-colors"
          >
            Create Disclosure Draft
          </button>
        )}
      </div>

      {!isAdmin && (
        <div className="rounded-md border border-border-default bg-surface-subtle p-3 text-xs text-text-secondary">
          <strong>Read-only access:</strong> As NGO Finance, you can inspect disclosure drafts,
          financial calculations, and public previews. Only an NGO Admin can create, edit, or submit
          disclosures for moderation.
        </div>
      )}

      {/* Filters */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border-default bg-surface-card p-4">
        <div className="flex items-center gap-3">
          <label htmlFor="disclosure-status-filter" className="text-xs font-medium text-text-secondary">
            Status
          </label>
          <select
            id="disclosure-status-filter"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value as '' | DisclosureStatus)}
            className="rounded-md border border-border-default bg-surface-card px-3 py-1.5 text-sm text-text-primary"
          >
            {STATUS_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </select>
        </div>
        <Link
          to={`/ngos/${activeOrgId}`}
          className="text-xs font-medium text-brand-primary hover:underline"
        >
          View Live Public Profile →
        </Link>
      </div>

      {listQuery.isLoading ? (
        <div className="space-y-3">
          <LoadingSkeleton className="h-24" />
          <LoadingSkeleton className="h-24" />
        </div>
      ) : listQuery.isError ? (
        <ErrorPanel
          message="Could not load organization disclosure snapshots."
          onRetry={() => listQuery.refetch()}
        />
      ) : disclosures.length === 0 ? (
        <EmptyState
          title="No disclosure snapshots found"
          description="Create a disclosure draft from verified organizational facts and preview the exact JANVISHWAS public profile before submitting."
        />
      ) : (
        <div className="space-y-3">
          {disclosures.map((snap) => (
            <div
              key={snap.id}
              className="rounded-lg border border-border-default bg-surface-card p-5 space-y-3"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <h2 className="text-h4 font-semibold text-text-primary">
                      {snap.public_name} (v{snap.version_number})
                    </h2>
                    <DisclosureStatusBadge status={snap.status} />
                  </div>
                  <p className="mt-1 text-xs text-text-muted">
                    {snap.public_state} · {snap.public_district} · {snap.public_sector}
                    {snap.reporting_period_start &&
                      ` · Period: ${snap.reporting_period_start} to ${snap.reporting_period_end ?? 'present'}`}
                  </p>
                </div>
                <Link
                  to={`/dashboard/${activeOrgId}/disclosures/${snap.id}`}
                  className="px-3 py-1.5 rounded-md border border-border-default text-xs font-medium text-text-primary hover:bg-surface-subtle transition-colors"
                >
                  Open Snapshot →
                </Link>
              </div>

              {snap.moderation_reason && (
                <div
                  className={`rounded-md border p-3 text-xs ${
                    snap.status === 'retracted'
                      ? 'border-danger/30 bg-red-50 text-danger'
                      : 'border-warning/30 bg-yellow-50 text-warning'
                  }`}
                >
                  <strong>Moderation Feedback:</strong> {snap.moderation_reason}
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-border-default text-xs text-text-muted">
                <div className="flex flex-wrap items-center gap-2">
                  <span>{snap.item_count} disclosed items</span>
                  {Object.entries(snap.source_completeness_summary ?? {}).map(([srcStatus, count]) => (
                    <span key={srcStatus} className="inline-flex items-center gap-1">
                      <SourceBadge status={srcStatus} />
                      <span>×{count}</span>
                    </span>
                  ))}
                </div>
                <div className="flex flex-wrap gap-3">
                  {snap.submitted_at && (
                    <span>Submitted: {new Date(snap.submitted_at).toLocaleDateString('en-IN')}</span>
                  )}
                  {snap.published_at && (
                    <span>Published: {new Date(snap.published_at).toLocaleDateString('en-IN')}</span>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      )}

      {/* Create Draft Modal */}
      {showCreateModal && (
        <Modal isOpen title="Create Public Disclosure Draft" onClose={() => setShowCreateModal(false)} maxWidthClass="max-w-lg">
          <div className="space-y-4">

            {formError && <ErrorPanel message={formError} />}

            <form onSubmit={handleCreateSubmit} className="space-y-3">
              <div>
                <label htmlFor="draft-public-name" className="block text-xs font-medium text-text-secondary">
                  Public Name (leave blank to default from Organization)
                </label>
                <input
                  id="draft-public-name"
                  type="text"
                  value={form.public_name ?? ''}
                  onChange={(e) => setForm((f) => ({ ...f, public_name: e.target.value }))}
                  placeholder={factsQuery.data?.data?.organization_defaults.public_name ?? 'Organization public name'}
                  className="mt-1 w-full rounded-md border border-border-default px-3 py-2 text-sm"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label htmlFor="draft-state" className="block text-xs font-medium text-text-secondary">
                    Public State
                  </label>
                  <input
                    id="draft-state"
                    type="text"
                    value={form.public_state ?? ''}
                    onChange={(e) => setForm((f) => ({ ...f, public_state: e.target.value }))}
                    placeholder={factsQuery.data?.data?.organization_defaults.public_state ?? 'State'}
                    className="mt-1 w-full rounded-md border border-border-default px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label htmlFor="draft-district" className="block text-xs font-medium text-text-secondary">
                    Public District
                  </label>
                  <input
                    id="draft-district"
                    type="text"
                    value={form.public_district ?? ''}
                    onChange={(e) => setForm((f) => ({ ...f, public_district: e.target.value }))}
                    placeholder={factsQuery.data?.data?.organization_defaults.public_district ?? 'District'}
                    className="mt-1 w-full rounded-md border border-border-default px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="draft-sector" className="block text-xs font-medium text-text-secondary">
                  Public Sector
                </label>
                <input
                  id="draft-sector"
                  type="text"
                  value={form.public_sector ?? ''}
                  onChange={(e) => setForm((f) => ({ ...f, public_sector: e.target.value }))}
                  placeholder={factsQuery.data?.data?.organization_defaults.public_sector ?? 'Sector'}
                  className="mt-1 w-full rounded-md border border-border-default px-3 py-2 text-sm"
                />
              </div>

              <div>
                <label htmlFor="draft-desc" className="block text-xs font-medium text-text-secondary">
                  Public Summary Description
                </label>
                <textarea
                  id="draft-desc"
                  rows={3}
                  value={form.public_description ?? ''}
                  onChange={(e) => setForm((f) => ({ ...f, public_description: e.target.value }))}
                  placeholder="Concise public mission summary (avoid personal PII or private bank/tax identifiers)"
                  className="mt-1 w-full rounded-md border border-border-default px-3 py-2 text-sm"
                />
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label htmlFor="draft-period-start" className="block text-xs font-medium text-text-secondary">
                    Reporting Period Start
                  </label>
                  <input
                    id="draft-period-start"
                    type="date"
                    value={form.reporting_period_start ?? ''}
                    onChange={(e) =>
                      setForm((f) => ({ ...f, reporting_period_start: e.target.value }))
                    }
                    className="mt-1 w-full rounded-md border border-border-default px-3 py-2 text-sm"
                  />
                </div>
                <div>
                  <label htmlFor="draft-period-end" className="block text-xs font-medium text-text-secondary">
                    Reporting Period End
                  </label>
                  <input
                    id="draft-period-end"
                    type="date"
                    value={form.reporting_period_end ?? ''}
                    onChange={(e) =>
                      setForm((f) => ({ ...f, reporting_period_end: e.target.value }))
                    }
                    className="mt-1 w-full rounded-md border border-border-default px-3 py-2 text-sm"
                  />
                </div>
              </div>

              <div className="flex justify-end gap-2 pt-3 border-t border-border-default">
                <button
                  type="button"
                  onClick={() => setShowCreateModal(false)}
                  className="px-4 py-2 rounded-md border border-border-default text-sm text-text-secondary"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={createMutation.isPending}
                  className="px-4 py-2 rounded-md bg-brand-primary text-white text-sm font-medium disabled:opacity-50"
                >
                  {createMutation.isPending ? 'Creating...' : 'Create Draft'}
                </button>
              </div>
            </form>
          </div>
        </Modal>
      )}
    </div>
  )
}
