import { PageHeader } from '@/components/PageHeader'
import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { reviewCasesApi, type ReviewCaseListItemDto } from '@/lib/api'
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

const STATUS_OPTIONS = [
  { value: '', label: 'All Case Statuses' },
  { value: 'new', label: 'New' },
  { value: 'under_review', label: 'Under Review' },
  { value: 'clarification_requested', label: 'Clarification Requested' },
  { value: 'response_received', label: 'Response Received' },
  { value: 'resolved', label: 'Resolved' },
  { value: 'unsubstantiated', label: 'Unsubstantiated' },
  { value: 'escalated', label: 'Escalated' },
]

const RULE_OPTIONS = [
  { value: '', label: 'All GrantTrace Rules' },
  { value: 'RULE-01', label: 'RULE-01 · Duplicate Invoice' },
  { value: 'RULE-02', label: 'RULE-02 · Budget Category Overspend' },
  { value: 'RULE-03', label: 'RULE-03 · Out-of-Period' },
  { value: 'RULE-04', label: 'RULE-04 · Missing Required Evidence' },
  { value: 'RULE-05', label: 'RULE-05 · Balance Mismatch' },
]

export function CaseQueue() {
  const [searchParams, setSearchParams] = useSearchParams()
  const [statusFilter, setStatusFilter] = useState(searchParams.get('status') || '')
  const [ruleFilter, setRuleFilter] = useState(searchParams.get('rule_code') || '')
  const [page, setPage] = useState(1)

  const [cases, setCases] = useState<ReviewCaseListItemDto[]>([])
  const [meta, setMeta] = useState({ page: 1, page_size: 20, total: 0, total_pages: 0 })
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const loadCases = async (targetPage = page, targetStatus = statusFilter, targetRule = ruleFilter) => {
    setLoading(true)
    setError(null)
    try {
      const res = await reviewCasesApi.list({
        status: targetStatus || undefined,
        rule_code: targetRule || undefined,
        page: targetPage,
        page_size: 20,
      })
      setCases(res.data)
      if (res.meta) {
        setMeta(res.meta)
      }
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(msg || 'Failed to load assigned review cases.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadCases(page, statusFilter, ruleFilter)
  }, [page, statusFilter, ruleFilter])

  const handleStatusChange = (val: string) => {
    setStatusFilter(val)
    setPage(1)
    const next = new URLSearchParams(searchParams)
    if (val) next.set('status', val)
    else next.delete('status')
    setSearchParams(next)
  }

  const handleRuleChange = (val: string) => {
    setRuleFilter(val)
    setPage(1)
    const next = new URLSearchParams(searchParams)
    if (val) next.set('rule_code', val)
    else next.delete('rule_code')
    setSearchParams(next)
  }

  const columns: Array<TableColumn<ReviewCaseListItemDto>> = [
    {
      key: 'status',
      header: 'Status',
      render: (c) => (
        <div className="space-y-1">
          <ReviewCaseStatusBadge status={c.status} />
          <p className="text-[11px] text-text-muted">v{c.version}</p>
        </div>
      ),
    },
    {
      key: 'rule',
      header: 'Rule',
      render: (c) => (
        <div className="space-y-0.5">
          <Badge label={c.rule_code} variant="warning" />
          <p className="text-[11px] text-text-muted">Ruleset {c.ruleset_version}</p>
        </div>
      ),
    },
    {
      key: 'context',
      header: 'Organization & Grant',
      render: (c) => (
        <div className="space-y-0.5">
          <p className="font-medium text-text-primary">{c.organization_name}</p>
          <p className="text-xs text-text-secondary">{c.grant_name}</p>
        </div>
      ),
    },
    {
      key: 'summary',
      header: 'Review Candidate Summary',
      render: (c) => (
        <div className="max-w-md space-y-0.5">
          <Link to={`/review/cases/${c.id}`} className="font-medium text-link hover:underline">
            {c.finding_summary}
          </Link>
          {c.clarification_rounds > 0 && (
            <p className="text-xs text-text-muted">
              {c.clarification_rounds} clarification round(s)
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
        <span className="font-semibold whitespace-nowrap">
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
      header: 'Inspect',
      align: 'right',
      render: (c) => (
        <Link
          to={`/review/cases/${c.id}`}
          className="text-xs font-medium text-link hover:underline whitespace-nowrap"
        >
          Open Case →
        </Link>
      ),
    },
  ]

  return (
    <div className="page-layout space-y-6">
      <PageHeader className="flex flex-wrap items-center justify-between gap-4 border-b border-border-default pb-4">
        <div>
          <h1 className="text-h1 font-semibold text-text-primary">Assigned Review Cases</h1>
          <p className="text-sm text-text-secondary mt-1">
            Scoped GrantTrace review candidates assigned to you for evidence verification and clarification.
          </p>
        </div>
        <Link to="/review/dashboard" className="text-sm text-link hover:underline">
          ← Reviewer Dashboard
        </Link>
      </PageHeader>

      <Alert
        variant="info"
        message="This finding is a review candidate and does not establish fraud or misconduct."
      />

      <Card title="Filter Assigned Cases">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 items-end">
          <Select
            id="case-queue-status"
            label="Case Status"
            name="status"
            value={statusFilter}
            onChange={(e) => handleStatusChange(e.target.value)}
          >
            {STATUS_OPTIONS.map((opt) => (
              <option key={opt.value} value={opt.value}>
                {opt.label}
              </option>
            ))}
          </Select>
          <Select
            id="case-queue-rule"
            label="GrantTrace Rule"
            name="rule_code"
            value={ruleFilter}
            onChange={(e) => handleRuleChange(e.target.value)}
          >
            {RULE_OPTIONS.map((opt) => (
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
                setRuleFilter('')
                setPage(1)
                setSearchParams({})
              }}
            >
              Reset Filters
            </Button>
          </div>
        </div>
      </Card>

      {error && (
        <div className="space-y-2">
          <ErrorPanel message={error} />
          <Button variant="secondary" size="sm" onClick={() => void loadCases(page, statusFilter, ruleFilter)}>
            Retry
          </Button>
        </div>
      )}

      {loading ? (
        <LoadingSkeleton className="h-64" />
      ) : (
        <Card title={`Cases (${meta.total})`}>
          <DataTable
            caption="Assigned Review Cases"
            unitLabel="INR (₹)"
            columns={columns}
            rows={cases}
            keyExtractor={(c) => c.id}
            emptyMessage="No review cases match the active filters within your authorized scope."
          />
          {meta.total_pages > 1 && (
            <div className="mt-4">
              <Pagination
                page={meta.page}
                pageSize={meta.page_size}
                total={meta.total}
                totalPages={meta.total_pages}
                onPageChange={(p) => setPage(p)}
              />
            </div>
          )}
        </Card>
      )}
    </div>
  )
}
