import { PageHeader } from '@/components/PageHeader'
import { useEffect, useState } from 'react'
import { Link, useParams, useSearchParams } from 'react-router-dom'
import { ngoClarificationsApi, type ReviewCaseListItemDto } from '@/lib/api'
import { useAuth } from '@/features/auth/AuthContext'
import { formatINR } from '@/lib/permissions'
import { Alert } from '@/components/Alert'
import { Badge } from '@/components/Badge'
import { Button } from '@/components/Button'
import { Card } from '@/components/Card'
import { DataTable, type TableColumn } from '@/components/DataTable'
import { ErrorPanel } from '@/components/ErrorPanel'
import { Select } from '@/components/FormField'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import { Pagination } from '@/components/Pagination'
import { ReviewCaseStatusBadge } from '@/components/ReviewCaseBadge'

const NGO_STATUS_OPTIONS = [
  { value: '', label: 'All Review Cases' },
  { value: 'clarification_requested', label: 'Action Required · Clarification Requested' },
  { value: 'response_received', label: 'Response Submitted' },
  { value: 'new', label: 'New' },
  { value: 'under_review', label: 'Under Review' },
  { value: 'resolved', label: 'Resolved' },
  { value: 'unsubstantiated', label: 'Unsubstantiated' },
  { value: 'escalated', label: 'Escalated' },
]

export function ClarificationsPage() {
  const { organizationId } = useParams<{ organizationId: string }>()
  const { user } = useAuth()
  const orgId = organizationId || user?.organization_memberships?.[0]?.organization_id || ''

  const [searchParams, setSearchParams] = useSearchParams()
  const [statusFilter, setStatusFilter] = useState(searchParams.get('status') || '')
  const [page, setPage] = useState(1)

  const [cases, setCases] = useState<ReviewCaseListItemDto[]>([])
  const [meta, setMeta] = useState({ page: 1, page_size: 20, total: 0, total_pages: 0 })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const loadCases = async (targetPage = page, targetStatus = statusFilter) => {
    if (!orgId) return
    setLoading(true)
    setError(null)
    try {
      const res = await ngoClarificationsApi.list(orgId, {
        status: targetStatus || undefined,
        page: targetPage,
        page_size: 20,
      })
      setCases(res.data)
      if (res.meta) setMeta(res.meta)
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(msg || 'Failed to load review cases and clarification requests.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadCases(page, statusFilter)
  }, [orgId, page, statusFilter])

  const pendingClarifications = cases.filter((c) => c.status === 'clarification_requested').length

  const columns: Array<TableColumn<ReviewCaseListItemDto>> = [
    {
      key: 'status',
      header: 'Status',
      render: (c) => <ReviewCaseStatusBadge status={c.status} />,
    },
    {
      key: 'rule',
      header: 'Rule & Grant',
      render: (c) => (
        <div className="space-y-0.5">
          <Badge label={c.rule_code} variant="warning" />
          <p className="text-xs font-medium text-text-primary mt-0.5">{c.grant_name}</p>
        </div>
      ),
    },
    {
      key: 'summary',
      header: 'Finding & Latest Question',
      render: (c) => (
        <div className="max-w-lg space-y-1">
          <Link
            to={`/dashboard/${orgId}/clarifications/${c.id}`}
            className="font-medium text-link hover:underline"
          >
            {c.finding_summary}
          </Link>
          {c.latest_clarification_message && (
            <p className="text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded px-2 py-1">
              Reviewer Question: {c.latest_clarification_message}
            </p>
          )}
        </div>
      ),
    },
    {
      key: 'difference',
      header: 'Difference (INR)',
      align: 'right',
      render: (c) => (
        <span className="whitespace-nowrap font-semibold">
          {c.difference_amount != null ? formatINR(c.difference_amount) : 'N/A'}
        </span>
      ),
    },
    {
      key: 'updated',
      header: 'Updated',
      render: (c) => (
        <span className="text-xs text-text-secondary whitespace-nowrap">
          {new Date(c.updated_at).toLocaleDateString('en-IN')}
        </span>
      ),
    },
    {
      key: 'actions',
      header: 'Action',
      align: 'right',
      render: (c) => (
        <Link
          to={`/dashboard/${orgId}/clarifications/${c.id}`}
          className="text-xs font-medium text-link hover:underline whitespace-nowrap"
        >
          {c.status === 'clarification_requested' ? 'Submit Response →' : 'View Details →'}
        </Link>
      ),
    },
  ]

  return (
    <div className="page-layout space-y-6">
      <PageHeader className="flex flex-wrap items-center justify-between gap-4 border-b border-border-default pb-4">
        <div>
          <h1 className="text-h1 font-semibold text-text-primary">Clarification Requests &amp; Review Cases</h1>
          <p className="text-sm text-text-secondary mt-1">
            Respond to reviewer questions on GrantTrace findings and attach supporting private evidence.
          </p>
        </div>
        <Link to={`/dashboard/${orgId}/reconciliations`} className="text-sm text-link hover:underline">
          ← GrantTrace Reconciliation
        </Link>
      </PageHeader>

      <Alert
        variant="info"
        message="This finding is a review candidate and does not establish fraud or misconduct. Submitting a clarification updates the case timeline without mutating posted historical ledger entries."
      />

      {pendingClarifications > 0 && (
        <Alert
          variant="warning"
          message={`You have ${pendingClarifications} review case(s) awaiting an NGO clarification response.`}
        />
      )}

      <Card title="Filter Review Cases">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 items-end">
          <Select
            id="ngo-clarifications-status"
            label="Case Status"
            name="status"
            value={statusFilter}
            onChange={(e) => {
              const v = e.target.value
              setStatusFilter(v)
              setPage(1)
              const next = new URLSearchParams(searchParams)
              if (v) next.set('status', v)
              else next.delete('status')
              setSearchParams(next)
            }}
          >
            {NGO_STATUS_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </Select>
          <div className="flex gap-2">
            <Button
              variant="secondary"
              onClick={() => {
                setStatusFilter('')
                setPage(1)
                setSearchParams({})
              }}
            >
              Show All Cases
            </Button>
          </div>
        </div>
      </Card>

      {error && (
        <div className="space-y-2">
          <ErrorPanel message={error} />
          <Button variant="secondary" size="sm" onClick={() => void loadCases(page, statusFilter)}>
            Retry
          </Button>
        </div>
      )}

      {loading ? (
        <LoadingSkeleton className="h-64" />
      ) : (
        <Card title={`Organization Review Cases (${meta.total})`}>
          <DataTable
            caption="Organization Review Cases"
            unitLabel="INR (₹)"
            columns={columns}
            rows={cases}
            keyExtractor={(c) => c.id}
            emptyMessage="No review cases have been opened for this organization yet."
          />
          {meta.total_pages > 1 && (
            <div className="mt-4">
              <Pagination
                page={meta.page}
                pageSize={meta.page_size}
                total={meta.total}
                totalPages={meta.total_pages}
                onPageChange={setPage}
              />
            </div>
          )}
        </Card>
      )}
    </div>
  )
}
