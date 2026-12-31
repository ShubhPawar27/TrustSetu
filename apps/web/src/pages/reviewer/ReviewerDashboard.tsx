import { PageHeader } from '@/components/PageHeader'
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import {
  reviewCasesApi,
  type ReviewCaseListItemDto,
  type ReviewQueueWorkloadDto,
} from '@/lib/api'
import { useAuth } from '@/features/auth/AuthContext'
import { formatINR } from '@/lib/permissions'
import { Alert } from '@/components/Alert'
import { Badge } from '@/components/Badge'
import { Card } from '@/components/Card'
import { EmptyState } from '@/components/EmptyState'
import { ErrorPanel } from '@/components/ErrorPanel'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import { ReviewCaseStatusBadge, ReviewEventBadge } from '@/components/ReviewCaseBadge'

export function ReviewerDashboard() {
  const { user } = useAuth()
  const [workload, setWorkload] = useState<ReviewQueueWorkloadDto | null>(null)
  const [recentCases, setRecentCases] = useState<ReviewCaseListItemDto[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const load = async () => {
    setLoading(true)
    setError(null)
    try {
      const [wRes, cRes] = await Promise.all([
        reviewCasesApi.getWorkload(),
        reviewCasesApi.list({ page: 1, page_size: 8 }),
      ])
      setWorkload(wRes.data)
      setRecentCases(cRes.data)
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(msg || 'Failed to load reviewer workload summary.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void load()
  }, [])

  if (loading) {
    return (
      <div className="page-layout space-y-6">
        <LoadingSkeleton className="h-10 w-72" />
        <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
          <LoadingSkeleton className="h-24" />
          <LoadingSkeleton className="h-24" />
          <LoadingSkeleton className="h-24" />
          <LoadingSkeleton className="h-24" />
        </div>
        <LoadingSkeleton className="h-64" />
      </div>
    )
  }

  if (error) {
    return (
      <div className="page-layout space-y-3">
        <ErrorPanel message={error} />
        <button
          type="button"
          onClick={() => void load()}
          className="text-sm font-medium text-link hover:underline"
        >
          Retry
        </button>
      </div>
    )
  }

  const counts = workload?.counts_by_status ?? {}
  const attentionCount = (counts.new ?? 0) + (counts.response_received ?? 0) + (counts.under_review ?? 0)

  return (
    <div className="page-layout space-y-6">
      <PageHeader className="flex flex-wrap items-center justify-between gap-4 border-b border-border-default pb-4">
        <div>
          <h1 className="text-h1 font-semibold text-text-primary">Reviewer Dashboard</h1>
          <p className="text-sm text-text-secondary mt-1">
            Scoped case workload, active clarification cycles, and recent institutional audit activity.
          </p>
        </div>
        <Link
          to="/review/cases"
          className="px-4 py-2 text-sm font-medium bg-brand-primary text-white rounded-md hover:bg-brand-primary/90"
        >
          Open Full Case Queue →
        </Link>
      </PageHeader>

      <Alert
        variant="warning"
        message="This finding is a review candidate and does not establish fraud or misconduct. All review decisions require human assessment and supporting rationale."
      />

      {/* Live Database KPI Tiles */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <Card>
          <p className="text-xs font-semibold text-text-muted uppercase">Assigned Organizations</p>
          <p className="mt-2 text-2xl font-bold text-text-primary">
            {workload?.assigned_organizations_count ?? new Set((user?.reviewer_assignments ?? []).map((a) => a.organization_id)).size}
          </p>
          <p className="text-xs text-text-secondary mt-1">
            {workload?.total_grants_under_review ?? 0} grant(s) under review
          </p>
        </Card>
        <Card>
          <p className="text-xs font-semibold text-text-muted uppercase">Needs Reviewer Action</p>
          <p className="mt-2 text-2xl font-bold text-brand-primary">{attentionCount}</p>
          <p className="text-xs text-text-secondary mt-1">
            {counts.new ?? 0} new · {counts.response_received ?? 0} responses received
          </p>
        </Card>
        <Card>
          <p className="text-xs font-semibold text-text-muted uppercase">Evidence &amp; Completeness</p>
          <p className="mt-2 text-2xl font-bold text-status-warning">
            {workload?.missing_evidence_count ?? 0}
          </p>
          <p className="text-xs text-text-secondary mt-1">
            Missing evidence · Completeness:{' '}
            {workload?.data_completeness_pct != null ? `${workload.data_completeness_pct}%` : 'Not Available'}
          </p>
        </Card>
        <Card>
          <p className="text-xs font-semibold text-text-muted uppercase">Finalized Decisions</p>
          <p className="mt-2 text-2xl font-bold text-status-success">
            {(counts.resolved ?? 0) + (counts.unsubstantiated ?? 0) + (counts.escalated ?? 0)}
          </p>
          <p className="text-xs text-text-secondary mt-1">
            {counts.resolved ?? 0} resolved · {counts.unsubstantiated ?? 0} unsubstantiated ·{' '}
            {workload?.upcoming_deadlines_count ?? 0} open deadlines
          </p>
        </Card>
      </div>

      {/* Status quick filters */}
      <Card title="Queue Breakdown by Status">
        <div className="flex flex-wrap gap-2">
          {Object.entries(counts).map(([status, count]) => (
            <Link
              key={status}
              to={`/review/cases?status=${status}`}
              className="inline-flex items-center gap-2 px-3 py-1.5 rounded-md border border-border-default hover:bg-surface-subtle text-sm"
            >
              <ReviewCaseStatusBadge status={status} />
              <span className="font-semibold text-text-primary">{count}</span>
            </Link>
          ))}
        </div>
      </Card>

      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Priority Assigned Cases */}
        <div className="lg:col-span-2">
          <Card title="Assigned Review Cases" subtitle="Most recently updated cases in your scope">
            {recentCases.length === 0 ? (
              <EmptyState
                title="No assigned cases yet"
                description="Cases assigned to you by a Platform Administrator within your active scope will appear here."
              />
            ) : (
              <div className="divide-y divide-border-default">
                {recentCases.map((c) => (
                  <div key={c.id} className="py-3.5 flex flex-wrap items-start justify-between gap-3">
                    <div className="space-y-1 min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge label={c.rule_code} variant="warning" />
                        <ReviewCaseStatusBadge status={c.status} />
                        <span className="text-xs font-medium text-text-muted">
                          {c.organization_name} · {c.grant_name}
                        </span>
                      </div>
                      <Link
                        to={`/review/cases/${c.id}`}
                        className="block text-sm font-medium text-link hover:underline"
                      >
                        {c.finding_summary}
                      </Link>
                      {c.difference_amount != null && (
                        <p className="text-xs text-text-secondary">
                          Difference: {formatINR(c.difference_amount)}
                        </p>
                      )}
                    </div>
                    <Link
                      to={`/review/cases/${c.id}`}
                      className="text-xs font-medium text-link hover:underline whitespace-nowrap"
                    >
                      Inspect Case →
                    </Link>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </div>

        {/* Active Scopes & Recent Activity */}
        <div className="space-y-6">
          <Card title="Authorized Review Scopes">
            {(user?.reviewer_assignments ?? []).length === 0 ? (
              <p className="text-sm text-text-muted">No active assignments.</p>
            ) : (
              <ul className="space-y-2 text-xs">
                {user!.reviewer_assignments.map((a, idx) => (
                  <li
                    key={`${a.organization_id}-${idx}`}
                    className="p-2.5 rounded border border-border-default bg-surface-subtle/50 space-y-1"
                  >
                    <div className="flex items-center justify-between gap-2">
                      <Link
                        to={`/review/organizations/${a.organization_id}/grants`}
                        className="font-semibold text-link hover:underline"
                      >
                        {a.organization_name || 'Assigned Organization'}
                      </Link>
                      <Badge label={a.scope_type.toUpperCase()} variant="info" />
                    </div>
                    {a.grant_name && (
                      <p className="text-text-secondary">Grant: {a.grant_name}</p>
                    )}
                    {a.project_name && (
                      <p className="text-text-secondary">Project: {a.project_name}</p>
                    )}
                  </li>
                ))}
              </ul>
            )}
          </Card>

          <Card title="Recent Case Activity">
            {(workload?.recent_events ?? []).length === 0 ? (
              <p className="text-sm text-text-muted">No recent case events.</p>
            ) : (
              <ul className="space-y-3">
                {workload!.recent_events.map((ev) => (
                  <li key={ev.id} className="text-xs border-b border-border-default pb-2 last:border-0">
                    <div className="flex items-center justify-between gap-2">
                      <ReviewEventBadge eventType={ev.event_type} />
                      <span className="text-[11px] text-text-muted">
                        {new Date(ev.created_at).toLocaleDateString('en-IN')}
                      </span>
                    </div>
                    {ev.message && (
                      <p className="mt-1 text-text-secondary line-clamp-2">{ev.message}</p>
                    )}
                    <Link
                      to={`/review/cases/${ev.review_case_id}`}
                      className="mt-1 inline-block text-[11px] text-link hover:underline"
                    >
                      Open Case →
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Card>
        </div>
      </div>
    </div>
  )
}
