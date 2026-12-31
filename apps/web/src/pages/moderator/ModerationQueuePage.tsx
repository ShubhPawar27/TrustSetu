import { PageHeader } from '@/components/PageHeader'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { moderationApi, type DisclosureStatus } from '@/lib/api'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import { ErrorPanel } from '@/components/ErrorPanel'
import { EmptyState } from '@/components/EmptyState'
import { DisclosureStatusBadge } from '@/components/DisclosureStatusBadge'
import { SourceBadge } from '@/components/SourceBadge'

type ModStatusFilter = '' | Exclude<DisclosureStatus, 'draft'>

const FILTER_TABS: Array<{ status: ModStatusFilter; label: string }> = [
  { status: '', label: 'All Moderation Records' },
  { status: 'submitted', label: 'Submitted' },
  { status: 'returned', label: 'Returned' },
  { status: 'published', label: 'Published' },
  { status: 'superseded', label: 'Superseded' },
  { status: 'retracted', label: 'Retracted' },
]

export function ModerationQueuePage() {
  const [statusFilter, setStatusFilter] = useState<ModStatusFilter>('submitted')
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)

  const queueQuery = useQuery({
    queryKey: ['moderation-disclosures', statusFilter, search, page],
    queryFn: () =>
      moderationApi.list({
        status: statusFilter || undefined,
        search: search.trim() || undefined,
        page,
        page_size: 20,
      }),
  })

  const counts = queueQuery.data?.meta?.counts_by_status ?? {}
  const items = queueQuery.data?.data ?? []
  const meta = queueQuery.data?.meta

  return (
    <div className="space-y-6">
      <PageHeader>
        <h1 className="text-h1 font-semibold text-text-primary">Publication Moderation Queue</h1>
        <p className="mt-1 text-sm text-text-secondary">
          Review submitted NGO public disclosure snapshots, verify privacy allowlists and source
          attribution, and publish, return for correction, or retract live snapshots.
        </p>
      </PageHeader>

      {/* Workload KPI cards */}
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
        {(['submitted', 'returned', 'published', 'superseded', 'retracted'] as const).map((st) => (
          <button
            key={st}
            type="button"
            onClick={() => {
              setStatusFilter(st)
              setPage(1)
            }}
            className={`rounded-lg border p-3 text-left transition-colors ${
              statusFilter === st
                ? 'border-brand-primary bg-brand-soft/40'
                : 'border-border-default bg-surface-card hover:bg-surface-subtle'
            }`}
          >
            <p className="text-xs text-text-muted capitalize">{st}</p>
            <p className="mt-1 text-h2 font-semibold text-text-primary font-tabular">
              {counts[st] ?? 0}
            </p>
          </button>
        ))}
      </div>

      {/* Filters */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border-default bg-surface-card p-4">
        <div className="flex flex-wrap gap-2">
          {FILTER_TABS.map((tab) => (
            <button
              key={tab.status || 'all'}
              type="button"
              onClick={() => {
                setStatusFilter(tab.status)
                setPage(1)
              }}
              className={`px-3 py-1.5 rounded-md text-xs font-medium transition-colors ${
                statusFilter === tab.status
                  ? 'bg-brand-primary text-white'
                  : 'border border-border-default text-text-secondary hover:bg-surface-subtle'
              }`}
            >
              {tab.label}
            </button>
          ))}
        </div>

        <input
          type="search"
          aria-label="Search NGO or public snapshot name"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value)
            setPage(1)
          }}
          placeholder="Search NGO name..."
          className="w-full sm:w-64 rounded-md border border-border-default px-3 py-1.5 text-sm"
        />
      </div>

      {queueQuery.isLoading ? (
        <div className="space-y-3">
          <LoadingSkeleton className="h-20" />
          <LoadingSkeleton className="h-20" />
        </div>
      ) : queueQuery.isError ? (
        <ErrorPanel
          message="Failed to load publication moderation queue."
          onRetry={() => queueQuery.refetch()}
        />
      ) : items.length === 0 ? (
        <EmptyState
          title="No disclosure snapshots in this queue view"
          description="Try switching the status filter or clearing the search query."
        />
      ) : (
        <div className="space-y-3">
          {items.map((row) => (
            <div
              key={row.id}
              className="rounded-lg border border-border-default bg-surface-card p-5 flex flex-wrap items-center justify-between gap-4"
            >
              <div className="space-y-1.5 min-w-0">
                <div className="flex flex-wrap items-center gap-2">
                  <h2 className="text-h4 font-semibold text-text-primary">
                    {row.public_name} (v{row.version_number})
                  </h2>
                  <DisclosureStatusBadge status={row.status} />
                </div>
                <p className="text-xs text-text-muted">
                  Organization: {row.organization_name} · {row.public_state}, {row.public_district}{' '}
                  · {row.public_sector}
                </p>
                <div className="flex flex-wrap items-center gap-2 text-xs text-text-muted">
                  <span>{row.item_count} items</span>
                  {Object.entries(row.source_completeness_summary ?? {}).map(([st, cnt]) => (
                    <span key={st} className="inline-flex items-center gap-1">
                      <SourceBadge status={st} />
                      <span>×{cnt}</span>
                    </span>
                  ))}
                  {row.submitted_at && (
                    <span>Submitted: {new Date(row.submitted_at).toLocaleString('en-IN')}</span>
                  )}
                </div>
              </div>

              <Link
                to={`/moderation/disclosures/${row.id}`}
                className="px-4 py-2 rounded-md bg-brand-primary text-white text-xs font-medium hover:bg-brand-primary/90 shrink-0"
              >
                Inspect &amp; Moderate →
              </Link>
            </div>
          ))}

          {meta && meta.total_pages > 1 && (
            <div className="flex items-center justify-between pt-2 text-xs text-text-secondary">
              <span>
                Page {meta.page} of {meta.total_pages} ({meta.total} total)
              </span>
              <div className="flex gap-2">
                <button
                  type="button"
                  disabled={page <= 1}
                  onClick={() => setPage((p) => p - 1)}
                  className="px-3 py-1 rounded border border-border-default disabled:opacity-40"
                >
                  Previous
                </button>
                <button
                  type="button"
                  disabled={page >= meta.total_pages}
                  onClick={() => setPage((p) => p + 1)}
                  className="px-3 py-1 rounded border border-border-default disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
