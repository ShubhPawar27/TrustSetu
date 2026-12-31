import { PageHeader } from '@/components/PageHeader'
import { Modal } from '@/components/Modal'
import { useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { moderationApi } from '@/lib/api'
import { formatINR } from '@/lib/permissions'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import { ErrorPanel } from '@/components/ErrorPanel'
import { DisclosureStatusBadge } from '@/components/DisclosureStatusBadge'
import { SourceBadge } from '@/components/SourceBadge'
import { PublicSnapshotPreview } from '@/components/PublicSnapshotPreview'

export function ModerationDetailPage() {
  const { snapshotId } = useParams<{ snapshotId: string }>()
  const queryClient = useQueryClient()

  const [actionError, setActionError] = useState<string | null>(null)
  const [actionSuccess, setActionSuccess] = useState<string | null>(null)
  const [showApproveConfirm, setShowApproveConfirm] = useState(false)
  const [showReturnBox, setShowReturnBox] = useState(false)
  const [returnReason, setReturnReason] = useState('')
  const [showRetractBox, setShowRetractBox] = useState(false)
  const [retractReason, setRetractReason] = useState('')
  const [retractConfirmed, setRetractConfirmed] = useState(false)

  const detailQuery = useQuery({
    queryKey: ['moderation-detail', snapshotId],
    queryFn: () => moderationApi.getDetail(snapshotId!),
    enabled: !!snapshotId,
  })

  const detail = detailQuery.data?.data

  function refresh() {
    queryClient.invalidateQueries({ queryKey: ['moderation-detail', snapshotId] })
    queryClient.invalidateQueries({ queryKey: ['moderation-disclosures'] })
  }

  function extractError(err: any, fallback: string): string {
    const apiErr = err?.response?.data?.error
    if (apiErr?.details?.length) {
      return `${apiErr.message} (${apiErr.details.map((d: any) => d.message).join('; ')})`
    }
    return apiErr?.message ?? err?.response?.data?.detail ?? fallback
  }

  const approveMutation = useMutation({
    mutationFn: () =>
      moderationApi.approve(snapshotId!, {
        confirm: true,
        expected_version: detail?.version,
      }),
    onSuccess: () => {
      setShowApproveConfirm(false)
      setActionError(null)
      setActionSuccess(
        `Snapshot v${detail?.version_number} approved and published to JANVISHWAS.`
      )
      refresh()
    },
    onError: (err) => {
      setShowApproveConfirm(false)
      setActionError(extractError(err, 'Failed to approve disclosure snapshot.'))
    },
  })

  const returnMutation = useMutation({
    mutationFn: () =>
      moderationApi.returnSnapshot(snapshotId!, {
        reason: returnReason,
        confirm: true,
        expected_version: detail?.version,
      }),
    onSuccess: () => {
      setShowReturnBox(false)
      setReturnReason('')
      setActionError(null)
      setActionSuccess('Snapshot returned to NGO with moderation feedback.')
      refresh()
    },
    onError: (err) => {
      // Preserve typed reason on error
      setActionError(extractError(err, 'Failed to return disclosure snapshot.'))
    },
  })

  const retractMutation = useMutation({
    mutationFn: () =>
      moderationApi.retract(snapshotId!, {
        reason: retractReason,
        confirm: true,
        expected_version: detail?.version,
      }),
    onSuccess: () => {
      setShowRetractBox(false)
      setRetractReason('')
      setRetractConfirmed(false)
      setActionError(null)
      setActionSuccess('Published snapshot retracted from JANVISHWAS public discovery.')
      refresh()
    },
    onError: (err) => {
      // Preserve typed reason on error
      setActionError(extractError(err, 'Failed to retract published snapshot.'))
    },
  })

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
        message="Unable to load moderation snapshot detail."
        onRetry={() => detailQuery.refetch()}
      />
    )
  }

  const actions = detail.available_actions ?? []
  const diff = detail.current_published_comparison

  return (
    <div className="space-y-6">
      {/* Header */}
      <PageHeader className="flex flex-wrap items-start justify-between gap-4">
        <div>
          <Link
            to="/moderation/disclosures"
            className="text-xs font-medium text-brand-primary hover:underline"
          >
            ← Back to Moderation Queue
          </Link>
          <div className="mt-2 flex flex-wrap items-center gap-3">
            <h1 className="text-h1 font-semibold text-text-primary">
              {detail.public_name} (v{detail.version_number})
            </h1>
            <DisclosureStatusBadge status={detail.status} />
          </div>
          <p className="mt-1 text-xs text-text-muted">
            Organization: {detail.organization_name} · Revision {detail.version} ·{' '}
            {detail.item_count} disclosed items
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {actions.includes('approve') && (
            <button
              type="button"
              onClick={() => {
                setActionError(null)
                setShowApproveConfirm(true)
              }}
              className="px-4 py-2 rounded-md bg-brand-primary text-white text-sm font-medium hover:bg-brand-primary/90"
            >
              Approve &amp; Publish
            </button>
          )}
          {actions.includes('return_for_correction') && (
            <button
              type="button"
              onClick={() => {
                setActionError(null)
                setShowReturnBox((v) => !v)
              }}
              className="px-4 py-2 rounded-md border border-warning text-warning text-sm font-medium hover:bg-yellow-50"
            >
              Return for Correction
            </button>
          )}
          {actions.includes('retract') && (
            <button
              type="button"
              onClick={() => {
                setActionError(null)
                setShowRetractBox((v) => !v)
              }}
              className="px-4 py-2 rounded-md border border-danger text-danger text-sm font-medium hover:bg-red-50"
            >
              Retract Publication
            </button>
          )}
        </div>
      </PageHeader>

      {/* Boundary notice */}
      <div className="rounded-md border border-border-default bg-surface-subtle p-3 text-xs text-text-secondary">
        <strong>Moderator Boundary:</strong> Inspection is limited to public snapshot fields,
        allowlist privacy checks, source metadata, and diff against the currently published version.
        Private NGO ledgers, vouchers, and raw storage objects are excluded.
      </div>

      {detail.moderation_reason && (
        <div className="rounded-md border border-border-default bg-surface-card p-3 text-sm text-text-primary">
          <strong>Recorded Moderation Reason:</strong> {detail.moderation_reason}
        </div>
      )}

      {actionError && <ErrorPanel message={actionError} />}
      {actionSuccess && (
        <div className="rounded-md border border-success/30 bg-green-50 p-3 text-sm text-success">
          {actionSuccess}
        </div>
      )}

      {/* Return Reason Panel */}
      {showReturnBox && (
        <section className="rounded-lg border border-warning/40 bg-surface-card p-5 space-y-3">
          <h2 className="text-h3 font-semibold text-text-primary">Return Snapshot for Correction</h2>
          <label htmlFor="return-reason-input" className="block text-xs font-medium text-text-secondary">
            Written Moderation Feedback (Required)
          </label>
          <textarea
            id="return-reason-input"
            rows={3}
            value={returnReason}
            onChange={(e) => setReturnReason(e.target.value)}
            placeholder="Specify required correction clearly for the NGO Admin..."
            className="w-full rounded-md border border-border-default px-3 py-2 text-sm"
          />
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowReturnBox(false)}
              className="px-3 py-1.5 rounded-md border border-border-default text-xs"
            >
              Cancel
            </button>
            <button
              type="button"
              disabled={returnMutation.isPending}
              onClick={() => returnMutation.mutate()}
              className="px-4 py-1.5 rounded-md bg-warning text-white text-xs font-medium disabled:opacity-50"
            >
              {returnMutation.isPending ? 'Returning...' : 'Submit Return Feedback'}
            </button>
          </div>
        </section>
      )}

      {/* Retract Reason Panel */}
      {showRetractBox && (
        <section className="rounded-lg border border-danger/40 bg-surface-card p-5 space-y-3">
          <h2 className="text-h3 font-semibold text-danger">Retract Live Publication</h2>
          <p className="text-xs text-text-secondary">
            Retracting removes this profile immediately from JANVISHWAS public search and detail
            pages while preserving immutable audit history.
          </p>
          <label htmlFor="retract-reason-input" className="block text-xs font-medium text-text-secondary">
            Written Retraction Reason (Required)
          </label>
          <textarea
            id="retract-reason-input"
            rows={3}
            value={retractReason}
            onChange={(e) => setRetractReason(e.target.value)}
            placeholder="Record factual reason for retracting this snapshot..."
            className="w-full rounded-md border border-border-default px-3 py-2 text-sm"
          />
          <label className="flex items-center gap-2 text-xs text-text-primary">
            <input
              type="checkbox"
              checked={retractConfirmed}
              onChange={(e) => setRetractConfirmed(e.target.checked)}
            />
            I confirm immediate removal of Snapshot v{detail.version_number} from public view.
          </label>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setShowRetractBox(false)}
              className="px-3 py-1.5 rounded-md border border-border-default text-xs"
            >
              Cancel
            </button>
            <button
              type="button"
              disabled={retractMutation.isPending || !retractConfirmed}
              onClick={() => retractMutation.mutate()}
              className="px-4 py-1.5 rounded-md bg-danger text-white text-xs font-medium disabled:opacity-50"
            >
              {retractMutation.isPending ? 'Retracting...' : 'Confirm Retraction'}
            </button>
          </div>
        </section>
      )}

      {/* Privacy Checks & Diff */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <section className="rounded-lg border border-border-default bg-surface-card p-5 space-y-3">
          <h2 className="text-h3 font-semibold text-text-primary">Privacy &amp; Source Checks</h2>
          <div className="space-y-2">
            {detail.privacy_checks.map((chk) => (
              <div
                key={chk.check_id}
                className={`rounded border px-3 py-2 text-xs ${
                  chk.passed
                    ? 'border-success/20 bg-green-50/50 text-text-primary'
                    : 'border-danger/30 bg-red-50 text-danger'
                }`}
              >
                <strong>{chk.passed ? 'PASS' : 'FAIL'}:</strong> {chk.label}
                {chk.details.length > 0 && (
                  <p className="mt-1 text-[11px] opacity-90">{chk.details.join(' ')}</p>
                )}
              </div>
            ))}
          </div>
          <div className="pt-2 border-t border-border-default flex flex-wrap gap-2 text-xs">
            {Object.entries(detail.source_completeness_summary ?? {}).map(([st, cnt]) => (
              <span key={st} className="inline-flex items-center gap-1">
                <SourceBadge status={st} />
                <span>×{cnt}</span>
              </span>
            ))}
          </div>
        </section>

        <section className="rounded-lg border border-border-default bg-surface-card p-5 space-y-3">
          <h2 className="text-h3 font-semibold text-text-primary">
            Comparison vs Live Published Snapshot
          </h2>
          {!diff ? (
            <p className="text-xs text-text-muted">
              No currently published snapshot exists for this organization (initial publication
              candidate or previously retracted).
            </p>
          ) : (
            <div className="space-y-2 text-xs">
              <p className="text-text-secondary">
                Comparing against live published <strong>v{diff.current_published_version_number}</strong>:
              </p>
              <ul className="list-disc pl-5 space-y-1 text-text-primary">
                <li>Identity changed: {diff.identity_changed ? 'Yes' : 'No'}</li>
                <li>Reporting period changed: {diff.period_changed ? 'Yes' : 'No'}</li>
                <li>Added items: {diff.added_items.length}</li>
                <li>Removed items: {diff.removed_items.length}</li>
                <li>Changed items: {diff.changed_items.length}</li>
              </ul>
              {diff.changed_items.map((ch, idx) => (
                <div key={idx} className="rounded bg-surface-subtle p-2">
                  <strong>{ch.label}</strong>: {ch.previous_amount ?? ch.previous_text ?? '—'} →{' '}
                  {ch.proposed_amount ?? ch.proposed_text ?? '—'}
                </div>
              ))}
            </div>
          )}
        </section>
      </div>

      {/* Items table + Public Preview */}
      <section className="rounded-lg border border-border-default bg-surface-card p-5 space-y-3">
        <h2 className="text-h3 font-semibold text-text-primary">
          Submitted Snapshot Items ({detail.items.length})
        </h2>
        <div className="space-y-2">
          {detail.items.map((item) => (
            <div
              key={item.id}
              className="flex flex-wrap items-start justify-between gap-3 rounded border border-border-default p-3"
            >
              <div>
                <p className="text-sm font-medium text-text-primary">
                  {item.label}{' '}
                  <span className="text-xs text-text-muted">({item.item_type})</span>
                </p>
                <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-text-muted">
                  <SourceBadge status={item.public_source_status} />
                  <span>{item.public_source_name}</span>
                  <span>({item.public_source_date})</span>
                </div>
              </div>
              <div className="text-sm font-semibold font-tabular text-text-primary">
                {item.amount_value != null ? formatINR(item.amount_value) : item.text_value}
              </div>
            </div>
          ))}
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="text-h3 font-semibold text-text-primary">
          Moderator Public Render Preview
        </h2>
        <PublicSnapshotPreview
          preview={detail.public_preview}
          bannerText="Moderator Preview: Approving publishes this exact snapshot and supersedes any older published version."
        />
      </section>

      {/* Approve Confirm Modal */}
      {showApproveConfirm && (
        <Modal isOpen title={`Approve & Publish Snapshot v${detail.version_number}?`} onClose={() => setShowApproveConfirm(false)} maxWidthClass="max-w-md">
          <div className="space-y-4">
            <p className="text-sm text-text-secondary">
              {diff
                ? `This will atomically supersede published Snapshot v${diff.current_published_version_number} and immediately make Snapshot v${detail.version_number} live on JANVISHWAS.`
                : `This will immediately publish Snapshot v${detail.version_number} to JANVISHWAS public search and detail pages.`}
            </p>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setShowApproveConfirm(false)}
                className="px-4 py-2 rounded-md border border-border-default text-sm text-text-secondary"
              >
                Cancel
              </button>
              <button
                type="button"
                disabled={approveMutation.isPending}
                onClick={() => approveMutation.mutate()}
                className="px-4 py-2 rounded-md bg-brand-primary text-white text-sm font-medium disabled:opacity-50"
              >
                {approveMutation.isPending ? 'Publishing...' : 'Confirm Publish'}
              </button>
            </div>
          </div>
        </Modal>
      )}
    </div>
  )
}
