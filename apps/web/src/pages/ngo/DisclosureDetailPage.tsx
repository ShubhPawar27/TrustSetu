import { PageHeader } from '@/components/PageHeader'
import { Modal } from '@/components/Modal'
import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  disclosuresApi,
  type AllowedDisclosureItemType,
  type CreateDisclosureItemParams,
} from '@/lib/api'
import { useAuth } from '@/features/auth/AuthContext'
import { formatINR, isNgoAdmin } from '@/lib/permissions'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import { ErrorPanel } from '@/components/ErrorPanel'
import { DisclosureStatusBadge } from '@/components/DisclosureStatusBadge'
import { SourceBadge } from '@/components/SourceBadge'
import { PublicSnapshotPreview } from '@/components/PublicSnapshotPreview'

const ITEM_TYPE_OPTIONS: Array<{
  value: AllowedDisclosureItemType
  label: string
  kind: 'amount' | 'text' | 'hybrid'
}> = [
  { value: 'funding_award', label: 'Funding Award (Amount)', kind: 'amount' },
  { value: 'funding_receipt', label: 'Funding Receipt (Amount)', kind: 'amount' },
  { value: 'expenditure_total', label: 'Total Recognized Expenditure (Amount)', kind: 'amount' },
  { value: 'expenditure_category', label: 'Expenditure Category Summary (Amount)', kind: 'amount' },
  { value: 'project_summary', label: 'Project Summary (Text)', kind: 'text' },
  { value: 'registration_reference', label: 'Public Registration Reference (Text)', kind: 'text' },
  { value: 'fcra_reference', label: 'FCRA Reference (Text)', kind: 'text' },
  { value: 'disclosure_availability', label: 'Disclosure Availability (Text)', kind: 'text' },
  { value: 'transparency_indicator', label: 'Transparency Indicator (Text/Amount)', kind: 'hybrid' },
]

export function DisclosureDetailPage() {
  const { organizationId, snapshotId } = useParams<{
    organizationId: string
    snapshotId: string
  }>()
  const { user } = useAuth()
  const queryClient = useQueryClient()
  const orgId = organizationId ?? ''
  const isAdmin = isNgoAdmin(user, orgId)

  const [actionError, setActionError] = useState<string | null>(null)
  const [actionSuccess, setActionSuccess] = useState<string | null>(null)
  const [showSubmitModal, setShowSubmitModal] = useState(false)

  // Metadata form state
  const [metaForm, setMetaForm] = useState({
    public_name: '',
    public_state: '',
    public_district: '',
    public_sector: '',
    public_description: '',
    reporting_period_start: '',
    reporting_period_end: '',
  })

  // Item builder state
  const [itemMode, setItemMode] = useState<'amount' | 'text'>('amount')
  const [itemForm, setItemForm] = useState<CreateDisclosureItemParams>({
    item_type: 'funding_award',
    label: '',
    amount_value: '',
    text_value: null,
    currency: 'INR',
    source_record_id: '',
    public_source_name: '',
    public_source_status: undefined,
    public_source_url: '',
  })

  const detailQuery = useQuery({
    queryKey: ['disclosure-detail', orgId, snapshotId],
    queryFn: () => disclosuresApi.getDetail(orgId, snapshotId!),
    enabled: !!orgId && !!snapshotId,
  })

  const detail = detailQuery.data?.data

  const factsQuery = useQuery({
    queryKey: [
      'disclosures-eligible-facts',
      orgId,
      detail?.reporting_period_start,
      detail?.reporting_period_end,
    ],
    queryFn: () =>
      disclosuresApi.getEligibleFacts(orgId, {
        period_start: detail?.reporting_period_start ?? undefined,
        period_end: detail?.reporting_period_end ?? undefined,
      }),
    enabled: !!orgId && !!detail,
  })

  useEffect(() => {
    if (detail) {
      setMetaForm({
        public_name: detail.public_name,
        public_state: detail.public_state,
        public_district: detail.public_district,
        public_sector: detail.public_sector,
        public_description: detail.public_description ?? '',
        reporting_period_start: detail.reporting_period_start ?? '',
        reporting_period_end: detail.reporting_period_end ?? '',
      })
    }
  }, [detail?.id, detail?.version])

  useEffect(() => {
    const sources = factsQuery.data?.data?.source_records ?? []
    if (sources.length > 0 && !itemForm.source_record_id) {
      setItemForm((prev) => ({
        ...prev,
        source_record_id: sources[0].id,
        public_source_name: sources[0].source_name,
        public_source_status: sources[0].source_status,
        public_source_url: sources[0].source_url ?? '',
      }))
    }
  }, [factsQuery.data?.data?.source_records])

  function refreshSnapshot() {
    queryClient.invalidateQueries({ queryKey: ['disclosure-detail', orgId, snapshotId] })
    queryClient.invalidateQueries({ queryKey: ['disclosures', orgId] })
  }

  function extractErrorMessage(err: any, fallback: string): string {
    const apiErr = err?.response?.data?.error
    if (apiErr?.details?.length) {
      return `${apiErr.message} (${apiErr.details.map((d: any) => d.message).join('; ')})`
    }
    return apiErr?.message ?? err?.response?.data?.detail ?? fallback
  }

  const updateMetaMutation = useMutation({
    mutationFn: () =>
      disclosuresApi.update(orgId, snapshotId!, {
        public_name: metaForm.public_name.trim(),
        public_state: metaForm.public_state.trim(),
        public_district: metaForm.public_district.trim(),
        public_sector: metaForm.public_sector.trim(),
        public_description: metaForm.public_description.trim() || null,
        reporting_period_start: metaForm.reporting_period_start || null,
        reporting_period_end: metaForm.reporting_period_end || null,
        expected_version: detail?.version,
      }),
    onSuccess: () => {
      setActionError(null)
      setActionSuccess('Draft metadata saved.')
      refreshSnapshot()
    },
    onError: (err) => setActionError(extractErrorMessage(err, 'Failed to update draft metadata.')),
  })

  const addItemMutation = useMutation({
    mutationFn: () => {
      const payload: CreateDisclosureItemParams = {
        item_type: itemForm.item_type,
        label: itemForm.label.trim(),
        amount_value: itemMode === 'amount' ? (itemForm.amount_value?.trim() ?? '') : null,
        text_value: itemMode === 'text' ? (itemForm.text_value?.trim() ?? '') : null,
        currency: itemMode === 'amount' ? 'INR' : null,
        source_record_id: itemForm.source_record_id,
        public_source_name: itemForm.public_source_name?.trim() || undefined,
        public_source_status: itemForm.public_source_status,
        public_source_url: itemForm.public_source_url?.trim() || null,
      }
      return disclosuresApi.addItem(orgId, snapshotId!, payload)
    },
    onSuccess: () => {
      setActionError(null)
      setActionSuccess('Disclosure item added and verified against source provenance.')
      setItemForm((prev) => ({
        ...prev,
        label: '',
        amount_value: itemMode === 'amount' ? '' : null,
        text_value: itemMode === 'text' ? '' : null,
      }))
      refreshSnapshot()
    },
    onError: (err) => setActionError(extractErrorMessage(err, 'Failed to add disclosure item.')),
  })

  const deleteItemMutation = useMutation({
    mutationFn: (itemId: string) => disclosuresApi.deleteItem(orgId, snapshotId!, itemId),
    onSuccess: () => {
      setActionError(null)
      setActionSuccess('Disclosure item removed.')
      refreshSnapshot()
    },
    onError: (err) => setActionError(extractErrorMessage(err, 'Failed to remove item.')),
  })

  const submitMutation = useMutation({
    mutationFn: () =>
      disclosuresApi.submit(orgId, snapshotId!, {
        confirm: true,
        expected_version: detail?.version,
      }),
    onSuccess: () => {
      setShowSubmitModal(false)
      setActionError(null)
      setActionSuccess('Snapshot submitted to Publication Moderator queue.')
      refreshSnapshot()
    },
    onError: (err) => {
      setShowSubmitModal(false)
      setActionError(extractErrorMessage(err, 'Failed to submit disclosure snapshot.'))
    },
  })

  function applySuggestedFact(
    itemType: AllowedDisclosureItemType,
    label: string,
    mode: 'amount' | 'text',
    value: string
  ) {
    setItemMode(mode)
    setItemForm((prev) => ({
      ...prev,
      item_type: itemType,
      label,
      amount_value: mode === 'amount' ? value : null,
      text_value: mode === 'text' ? value : null,
      currency: mode === 'amount' ? 'INR' : null,
    }))
  }

  if (detailQuery.isLoading) {
    return (
      <div className="space-y-4">
        <LoadingSkeleton className="h-10 w-64" />
        <LoadingSkeleton className="h-48" />
        <LoadingSkeleton className="h-64" />
      </div>
    )
  }

  if (detailQuery.isError || !detail) {
    return (
      <ErrorPanel
        message="Unable to load disclosure snapshot details."
        onRetry={() => detailQuery.refetch()}
      />
    )
  }

  const isEditable = isAdmin && (detail.status === 'draft' || detail.status === 'returned')
  const facts = factsQuery.data?.data
  const fin = facts?.financial_summary
  const sources = facts?.source_records ?? []

  return (
    <div className="space-y-6">
      {/* Header */}
      <PageHeader className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Link
            to={`/dashboard/${orgId}/disclosures`}
            className="text-xs font-medium text-brand-primary hover:underline"
          >
            ← Back to Public Disclosures
          </Link>
          <div className="mt-2 flex flex-wrap items-center gap-3">
            <h1 className="text-h1 font-semibold text-text-primary">
              {detail.public_name} — Version {detail.version_number}
            </h1>
            <DisclosureStatusBadge status={detail.status} />
          </div>
          <p className="mt-1 text-xs text-text-muted">
            Snapshot revision {detail.version} · {detail.item_count} disclosed items
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {detail.status === 'published' && (
            <Link
              to={`/ngos/${orgId}`}
              className="px-3 py-2 rounded-md border border-border-default text-xs font-medium text-text-primary hover:bg-surface-subtle"
            >
              View Live Public Profile →
            </Link>
          )}
          {isAdmin && detail.available_actions.includes('submit') && (
            <button
              type="button"
              onClick={() => setShowSubmitModal(true)}
              disabled={detail.items.length === 0}
              className="px-4 py-2 rounded-md bg-brand-primary text-white text-sm font-medium hover:bg-brand-primary/90 disabled:opacity-50"
            >
              Submit for Moderation
            </button>
          )}
        </div>
      </PageHeader>

      {detail.moderation_reason && (
        <div
          className={`rounded-lg border p-4 text-sm ${
            detail.status === 'retracted'
              ? 'border-danger/30 bg-red-50 text-danger'
              : 'border-warning/30 bg-yellow-50 text-warning'
          }`}
        >
          <strong>Moderator Feedback:</strong> {detail.moderation_reason}
        </div>
      )}

      {actionError && <ErrorPanel message={actionError} />}
      {actionSuccess && (
        <div className="rounded-md border border-success/30 bg-green-50 p-3 text-sm text-success">
          {actionSuccess}
        </div>
      )}

      {/* Privacy Checks Banner */}
      <section className="rounded-lg border border-border-default bg-surface-card p-5 space-y-2">
        <h2 className="text-h3 font-semibold text-text-primary">
          Privacy &amp; Allowlist Verification
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
          {detail.privacy_checks.map((chk) => (
            <div
              key={chk.check_id}
              className={`rounded border px-3 py-2 text-xs ${
                chk.passed
                  ? 'border-success/20 bg-green-50/50 text-text-primary'
                  : 'border-danger/30 bg-red-50 text-danger'
              }`}
            >
              <span className="font-semibold">{chk.passed ? 'PASS' : 'FAIL'}:</span> {chk.label}
              {chk.details.length > 0 && (
                <p className="mt-1 text-[11px] opacity-90">{chk.details.join(' ')}</p>
              )}
            </div>
          ))}
        </div>
      </section>

      {/* Current Published vs Proposed Comparison */}
      {detail.current_published_comparison && (
        <section className="rounded-lg border border-border-default bg-surface-card p-5 space-y-2">
          <h2 className="text-h3 font-semibold text-text-primary">
            Comparison vs Live Published Version (v
            {detail.current_published_comparison.current_published_version_number})
          </h2>
          <p className="text-xs text-text-secondary">
            Identity changed:{' '}
            {detail.current_published_comparison.identity_changed ? 'Yes' : 'No'} · Period
            changed: {detail.current_published_comparison.period_changed ? 'Yes' : 'No'} · Added
            items: {detail.current_published_comparison.added_items.length} · Removed items:{' '}
            {detail.current_published_comparison.removed_items.length} · Changed items:{' '}
            {detail.current_published_comparison.changed_items.length}
          </p>
        </section>
      )}

      <div className="grid grid-cols-1 xl:grid-cols-2 gap-6 items-start">
        {/* Left column: Draft Metadata + Eligible Facts + Item Builder */}
        <div className="space-y-6">
          <section className="rounded-lg border border-border-default bg-surface-card p-5 space-y-4">
            <h2 className="text-h3 font-semibold text-text-primary">Snapshot Public Metadata</h2>
            <form
              onSubmit={(e) => {
                e.preventDefault()
                updateMetaMutation.mutate()
              }}
              className="space-y-3"
            >
              <div>
                <label htmlFor="meta-public-name" className="block text-xs font-medium text-text-secondary">
                  Public Name
                </label>
                <input
                  id="meta-public-name"
                  type="text"
                  disabled={!isEditable}
                  value={metaForm.public_name}
                  onChange={(e) => setMetaForm((f) => ({ ...f, public_name: e.target.value }))}
                  className="mt-1 w-full rounded-md border border-border-default px-3 py-2 text-sm disabled:bg-surface-subtle"
                />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <div>
                  <label htmlFor="meta-state" className="block text-xs font-medium text-text-secondary">
                    State
                  </label>
                  <input
                    id="meta-state"
                    type="text"
                    disabled={!isEditable}
                    value={metaForm.public_state}
                    onChange={(e) => setMetaForm((f) => ({ ...f, public_state: e.target.value }))}
                    className="mt-1 w-full rounded-md border border-border-default px-3 py-2 text-sm disabled:bg-surface-subtle"
                  />
                </div>
                <div>
                  <label htmlFor="meta-district" className="block text-xs font-medium text-text-secondary">
                    District
                  </label>
                  <input
                    id="meta-district"
                    type="text"
                    disabled={!isEditable}
                    value={metaForm.public_district}
                    onChange={(e) => setMetaForm((f) => ({ ...f, public_district: e.target.value }))}
                    className="mt-1 w-full rounded-md border border-border-default px-3 py-2 text-sm disabled:bg-surface-subtle"
                  />
                </div>
                <div>
                  <label htmlFor="meta-sector" className="block text-xs font-medium text-text-secondary">
                    Sector
                  </label>
                  <input
                    id="meta-sector"
                    type="text"
                    disabled={!isEditable}
                    value={metaForm.public_sector}
                    onChange={(e) => setMetaForm((f) => ({ ...f, public_sector: e.target.value }))}
                    className="mt-1 w-full rounded-md border border-border-default px-3 py-2 text-sm disabled:bg-surface-subtle"
                  />
                </div>
              </div>
              <div>
                <label htmlFor="meta-desc" className="block text-xs font-medium text-text-secondary">
                  Public Summary
                </label>
                <textarea
                  id="meta-desc"
                  rows={3}
                  disabled={!isEditable}
                  value={metaForm.public_description}
                  onChange={(e) =>
                    setMetaForm((f) => ({ ...f, public_description: e.target.value }))
                  }
                  className="mt-1 w-full rounded-md border border-border-default px-3 py-2 text-sm disabled:bg-surface-subtle"
                />
              </div>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <div>
                  <label htmlFor="meta-period-start" className="block text-xs font-medium text-text-secondary">
                    Reporting Period Start
                  </label>
                  <input
                    id="meta-period-start"
                    type="date"
                    disabled={!isEditable}
                    value={metaForm.reporting_period_start}
                    onChange={(e) =>
                      setMetaForm((f) => ({ ...f, reporting_period_start: e.target.value }))
                    }
                    className="mt-1 w-full rounded-md border border-border-default px-3 py-2 text-sm disabled:bg-surface-subtle"
                  />
                </div>
                <div>
                  <label htmlFor="meta-period-end" className="block text-xs font-medium text-text-secondary">
                    Reporting Period End
                  </label>
                  <input
                    id="meta-period-end"
                    type="date"
                    disabled={!isEditable}
                    value={metaForm.reporting_period_end}
                    onChange={(e) =>
                      setMetaForm((f) => ({ ...f, reporting_period_end: e.target.value }))
                    }
                    className="mt-1 w-full rounded-md border border-border-default px-3 py-2 text-sm disabled:bg-surface-subtle"
                  />
                </div>
              </div>
              {isEditable && (
                <button
                  type="submit"
                  disabled={updateMetaMutation.isPending}
                  className="px-4 py-2 rounded-md border border-border-default bg-surface-subtle text-sm font-medium text-text-primary hover:bg-surface-card"
                >
                  {updateMetaMutation.isPending ? 'Saving...' : 'Save Metadata'}
                </button>
              )}
            </form>
          </section>

          {/* Eligible Facts Quick-Pick & Item Builder */}
          {isEditable && (
            <section className="rounded-lg border border-border-default bg-surface-card p-5 space-y-4">
              <div>
                <h2 className="text-h3 font-semibold text-text-primary">Add Disclosed Fact</h2>
                <p className="mt-1 text-xs text-text-muted">
                  Select a verified ledger aggregate or enter an allowlisted text indicator bound to
                  an organizational source record.
                </p>
              </div>

              {fin && (
                <div className="rounded-md bg-surface-subtle p-3 space-y-2">
                  <p className="text-xs font-semibold text-text-secondary">
                    Verified Organizational Totals (click to populate)
                  </p>
                  <div className="flex flex-wrap gap-2">
                    <button
                      type="button"
                      onClick={() =>
                        applySuggestedFact(
                          'funding_award',
                          'Total Sanctioned Grant Awards',
                          'amount',
                          fin.total_awarded
                        )
                      }
                      className="rounded border border-border-default bg-surface-card px-2.5 py-1 text-xs hover:border-brand-primary"
                    >
                      Award: {formatINR(fin.total_awarded)}
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        applySuggestedFact(
                          'funding_receipt',
                          'Total Funds Received',
                          'amount',
                          fin.total_received
                        )
                      }
                      className="rounded border border-border-default bg-surface-card px-2.5 py-1 text-xs hover:border-brand-primary"
                    >
                      Receipts: {formatINR(fin.total_received)}
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        if (fin.recognized_expenditure != null) {
                          applySuggestedFact(
                            'expenditure_total',
                            'Total Recognized Programme Expenditure',
                            'amount',
                            fin.recognized_expenditure
                          )
                        } else {
                          applySuggestedFact(
                            'disclosure_availability',
                            'Recognized Expenditure Availability',
                            'text',
                            'Not available for this reporting period'
                          )
                        }
                      }}
                      className="rounded border border-border-default bg-surface-card px-2.5 py-1 text-xs hover:border-brand-primary"
                    >
                      Posted Expenditure:{' '}
                      {fin.recognized_expenditure != null
                        ? formatINR(fin.recognized_expenditure)
                        : 'Not available'}
                    </button>
                  </div>
                </div>
              )}

              <form
                onSubmit={(e) => {
                  e.preventDefault()
                  addItemMutation.mutate()
                }}
                className="space-y-3"
              >
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label htmlFor="item-type" className="block text-xs font-medium text-text-secondary">
                      Item Category
                    </label>
                    <select
                      id="item-type"
                      value={itemForm.item_type}
                      onChange={(e) => {
                        const next = e.target.value as AllowedDisclosureItemType
                        const opt = ITEM_TYPE_OPTIONS.find((o) => o.value === next)
                        if (opt?.kind === 'amount') setItemMode('amount')
                        if (opt?.kind === 'text') setItemMode('text')
                        setItemForm((f) => ({ ...f, item_type: next }))
                      }}
                      className="mt-1 w-full rounded-md border border-border-default bg-surface-card px-3 py-2 text-sm"
                    >
                      {ITEM_TYPE_OPTIONS.map((o) => (
                        <option key={o.value} value={o.value}>
                          {o.label}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label htmlFor="item-source-id" className="block text-xs font-medium text-text-secondary">
                      Source Record (Required)
                    </label>
                    <select
                      id="item-source-id"
                      value={itemForm.source_record_id}
                      onChange={(e) => {
                        const src = sources.find((s) => s.id === e.target.value)
                        setItemForm((f) => ({
                          ...f,
                          source_record_id: e.target.value,
                          public_source_name: src?.source_name ?? '',
                          public_source_status: src?.source_status,
                          public_source_url: src?.source_url ?? '',
                        }))
                      }}
                      className="mt-1 w-full rounded-md border border-border-default bg-surface-card px-3 py-2 text-sm"
                    >
                      <option value="">Select source record...</option>
                      {sources.map((s) => (
                        <option key={s.id} value={s.id}>
                          {s.source_name} ({s.source_status})
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                <div>
                  <label htmlFor="item-label" className="block text-xs font-medium text-text-secondary">
                    Public Label
                  </label>
                  <input
                    id="item-label"
                    type="text"
                    required
                    value={itemForm.label}
                    onChange={(e) => setItemForm((f) => ({ ...f, label: e.target.value }))}
                    placeholder="e.g., Total Sanctioned Grant Awards (FY 2025-26)"
                    className="mt-1 w-full rounded-md border border-border-default px-3 py-2 text-sm"
                  />
                </div>

                {itemMode === 'amount' ? (
                  <div>
                    <label htmlFor="item-amount" className="block text-xs font-medium text-text-secondary">
                      Exact INR Amount (Decimal)
                    </label>
                    <input
                      id="item-amount"
                      type="text"
                      required
                      value={itemForm.amount_value ?? ''}
                      onChange={(e) =>
                        setItemForm((f) => ({ ...f, amount_value: e.target.value, text_value: null }))
                      }
                      placeholder="1200000.00"
                      className="mt-1 w-full rounded-md border border-border-default px-3 py-2 text-sm font-tabular"
                    />
                  </div>
                ) : (
                  <div>
                    <label htmlFor="item-text" className="block text-xs font-medium text-text-secondary">
                      Public Summary Text
                    </label>
                    <textarea
                      id="item-text"
                      rows={2}
                      required
                      value={itemForm.text_value ?? ''}
                      onChange={(e) =>
                        setItemForm((f) => ({ ...f, text_value: e.target.value, amount_value: null }))
                      }
                      placeholder="Public non-PII factual statement"
                      className="mt-1 w-full rounded-md border border-border-default px-3 py-2 text-sm"
                    />
                  </div>
                )}

                <button
                  type="submit"
                  disabled={addItemMutation.isPending || !itemForm.source_record_id}
                  className="px-4 py-2 rounded-md bg-brand-primary text-white text-sm font-medium disabled:opacity-50"
                >
                  {addItemMutation.isPending ? 'Adding...' : 'Add Item to Snapshot'}
                </button>
              </form>
            </section>
          )}

          {/* Disclosed Items Management List */}
          <section className="rounded-lg border border-border-default bg-surface-card p-5 space-y-3">
            <h2 className="text-h3 font-semibold text-text-primary">
              Snapshot Line Items ({detail.items.length})
            </h2>
            {detail.items.length === 0 ? (
              <p className="text-xs text-text-muted">No items disclosed yet.</p>
            ) : (
              <div className="space-y-2">
                {detail.items.map((item) => (
                  <div
                    key={item.id}
                    className="flex items-start justify-between gap-3 rounded border border-border-default p-3"
                  >
                    <div className="min-w-0 space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded bg-surface-subtle px-2 py-0.5 text-[11px] font-medium text-text-secondary">
                          {item.item_type}
                        </span>
                        <span className="text-sm font-medium text-text-primary">{item.label}</span>
                      </div>
                      <p className="text-sm font-semibold text-text-primary font-tabular">
                        {item.amount_value != null ? formatINR(item.amount_value) : item.text_value}
                      </p>
                      <div className="flex flex-wrap items-center gap-2 text-xs text-text-muted">
                        <SourceBadge status={item.public_source_status} />
                        <span>{item.public_source_name}</span>
                      </div>
                    </div>
                    {isEditable && (
                      <button
                        type="button"
                        onClick={() => deleteItemMutation.mutate(item.id)}
                        disabled={deleteItemMutation.isPending}
                        className="text-xs font-medium text-danger hover:underline shrink-0"
                      >
                        Remove
                      </button>
                    )}
                  </div>
                ))}
              </div>
            )}
          </section>
        </div>

        {/* Right column: Exact Public Preview */}
        <section className="space-y-3">
          <h2 className="text-h3 font-semibold text-text-primary">Exact JANVISHWAS Public Preview</h2>
          <PublicSnapshotPreview
            preview={detail.public_preview}
            bannerText="Exact Public View: This preview renders the identical allowlisted projection visitors will see once approved by a Publication Moderator."
          />
        </section>
      </div>

      {/* Submit Confirmation Modal */}
      {showSubmitModal && (
        <Modal isOpen title="Submit Disclosure for Moderation?" onClose={() => setShowSubmitModal(false)} maxWidthClass="max-w-md">
          <div className="space-y-4">
            <p className="text-sm text-text-secondary">
              Submitting locks Snapshot v{detail.version_number} ({detail.items.length} items) and
              routes it to the JANVISHWAS Publication Moderator queue. It will not become public
              until a Moderator explicitly approves it.
            </p>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setShowSubmitModal(false)}
                className="px-4 py-2 rounded-md border border-border-default text-sm text-text-secondary"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={submitMutation.isPending}
                onClick={() => submitMutation.mutate()}
                className="px-4 py-2 rounded-md bg-brand-primary text-white text-sm font-medium disabled:opacity-50"
              >
                {submitMutation.isPending ? 'Submitting...' : 'Confirm Submission'}
              </button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  )
}
