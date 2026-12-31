import { PageHeader } from '@/components/PageHeader'
import { useEffect, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import {
  allocationsApi,
  grantsApi,
  projectsApi,
  receiptsApi,
  reconciliationApi,
  reportsApi,
  type AllocationSummaryDto,
  type BudgetAllocationDto,
  type FundingReceiptDto,
  type GrantDetailDto,
  type ProjectDto,
  type ReconciliationRunDto,
} from '@/lib/api'
import { useAuth } from '@/features/auth/AuthContext'
import { canManageNgoFinance, formatINR, formatMoney } from '@/lib/permissions'
import { Alert } from '@/components/Alert'
import { Badge } from '@/components/Badge'
import { Button } from '@/components/Button'
import { Card } from '@/components/Card'
import { DataTable, type TableColumn } from '@/components/DataTable'
import { ErrorPanel } from '@/components/ErrorPanel'
import { FinancialChart } from '@/components/FinancialChart'
import { FinancialMetricTile } from '@/components/FinancialMetricTile'
import { Input, Select, Textarea } from '@/components/FormField'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import { Modal } from '@/components/Modal'
import { Pagination } from '@/components/Pagination'
import { EntityEvidenceSection } from '@/components/EntityEvidenceSection'

type GrantTab = 'overview' | 'receipts' | 'allocations' | 'evidence'

const DEFAULT_CATEGORIES = [
  'Infrastructure',
  'Equipment',
  'Monitoring',
  'Training',
  'Personnel',
  'Operations',
  'Administration',
]

function newIdempotencyKey(): string {
  if (typeof crypto !== 'undefined' && typeof crypto.randomUUID === 'function') {
    return `rcpt-${crypto.randomUUID()}`
  }
  return `rcpt-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`
}

export function GrantDetailPage() {
  const { organizationId, grantId } = useParams<{ organizationId: string; grantId: string }>()
  const location = useLocation()
  const { user } = useAuth()
  const orgId = organizationId || user?.organization_memberships?.[0]?.organization_id || ''
  const isReviewerRoute = location.pathname.startsWith('/review')
  const basePath = isReviewerRoute ? `/review/organizations/${orgId}` : `/dashboard/${orgId}`
  const canEdit = !isReviewerRoute && canManageNgoFinance(user, orgId)

  const [activeTab, setActiveTab] = useState<GrantTab>('overview')
  const [grant, setGrant] = useState<GrantDetailDto | null>(null)
  const [receipts, setReceipts] = useState<FundingReceiptDto[]>([])
  const [receiptsMeta, setReceiptsMeta] = useState({ page: 1, page_size: 20, total: 0, total_pages: 0 })
  const [allocations, setAllocations] = useState<BudgetAllocationDto[]>([])
  const [allocSummary, setAllocSummary] = useState<AllocationSummaryDto | null>(null)
  const [projects, setProjects] = useState<ProjectDto[]>([])
  const [latestRun, setLatestRun] = useState<ReconciliationRunDto | null>(null)

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  // Edit Grant Modal
  const [showEditGrant, setShowEditGrant] = useState(false)
  const [savingGrant, setSavingGrant] = useState(false)
  const [editGrantError, setEditGrantError] = useState<string | null>(null)
  const [editForm, setEditForm] = useState({
    grant_name: '',
    funding_source: '',
    sanction_reference: '',
    reporting_period: '',
    description: '',
    award_amount: '',
    start_date: '',
    end_date: '',
    status: 'active',
  })

  // Record Funding Receipt Modal
  const [showAddReceipt, setShowAddReceipt] = useState(false)
  const [savingReceipt, setSavingReceipt] = useState(false)
  const [receiptError, setReceiptError] = useState<string | null>(null)
  const [receiptForm, setReceiptForm] = useState({
    amount: '',
    received_date: '',
    reference_number: '',
    funding_source_reference: '',
    description: '',
    idempotency_key: newIdempotencyKey(),
  })

  // Add Budget Allocation Modal
  const [showAddAlloc, setShowAddAlloc] = useState(false)
  const [savingAlloc, setSavingAlloc] = useState(false)
  const [allocError, setAllocError] = useState<string | null>(null)
  const [allocForm, setAllocForm] = useState({
    project_id: '',
    category: 'Infrastructure',
    custom_category: '',
    allocated_amount: '',
    effective_date: '',
    notes: '',
  })

  // Revise Allocation Modal
  const [reviseTarget, setReviseTarget] = useState<BudgetAllocationDto | null>(null)
  const [revising, setRevising] = useState(false)
  const [reviseError, setReviseError] = useState<string | null>(null)
  const [reviseForm, setReviseForm] = useState({
    allocated_amount: '',
    effective_date: '',
    notes: '',
  })

  // Receipt Evidence Modal
  const [receiptEvidenceTarget, setReceiptEvidenceTarget] = useState<FundingReceiptDto | null>(null)

  // History Modal
  const [historyTarget, setHistoryTarget] = useState<BudgetAllocationDto | null>(null)
  const [historyRows, setHistoryRows] = useState<BudgetAllocationDto[]>([])
  const [loadingHistory, setLoadingHistory] = useState(false)

  useEffect(() => {
    if (!orgId || !grantId) {
      setError('Missing organization or grant identifier.')
      setLoading(false)
      return
    }
    loadAll()
  }, [orgId, grantId, receiptsMeta.page])

  async function loadAll() {
    if (!orgId || !grantId) return
    setLoading(true)
    setError(null)
    try {
      const [grantRes, recRes, allocRes, projRes, reconRes] = await Promise.all([
        grantsApi.get(orgId, grantId),
        receiptsApi.list(orgId, grantId, { page: receiptsMeta.page, page_size: 20 }),
        allocationsApi.listForGrant(orgId, grantId, { include_history: false }),
        projectsApi.list(orgId, { page: 1, page_size: 100 }),
        reconciliationApi
          .listForGrant(orgId, grantId, { page: 1, page_size: 1 })
          .catch(() => ({ data: [] as ReconciliationRunDto[] })),
      ])
      setLatestRun(reconRes.data[0] ?? null)
      setGrant(grantRes.data)
      setEditForm({
        grant_name: grantRes.data.grant_name,
        funding_source: grantRes.data.funding_source,
        sanction_reference: grantRes.data.sanction_reference || '',
        reporting_period: grantRes.data.reporting_period || '',
        description: grantRes.data.description || '',
        award_amount: grantRes.data.award_amount,
        start_date: grantRes.data.start_date,
        end_date: grantRes.data.end_date || '',
        status: grantRes.data.status,
      })
      setReceipts(recRes.data)
      if (recRes.meta) setReceiptsMeta(recRes.meta)
      setAllocations(allocRes.data)
      setAllocSummary(allocRes.summary)
      setProjects(projRes.data)
      if (projRes.data.length > 0 && !allocForm.project_id) {
        setAllocForm((prev) => ({ ...prev, project_id: projRes.data[0].id }))
      }
    } catch (err: any) {
      setError(err?.response?.data?.error?.message || 'Failed to load grant details.')
    } finally {
      setLoading(false)
    }
  }

  async function handleSaveGrant(e: React.FormEvent) {
    e.preventDefault()
    if (!orgId || !grantId) return
    if (editForm.end_date && editForm.start_date && editForm.end_date < editForm.start_date) {
      setEditGrantError('End date cannot be earlier than start date.')
      return
    }
    setSavingGrant(true)
    setEditGrantError(null)
    setSuccessMsg(null)
    try {
      await grantsApi.update(orgId, grantId, {
        grant_name: editForm.grant_name.trim(),
        funding_source: editForm.funding_source.trim(),
        sanction_reference: editForm.sanction_reference.trim(),
        reporting_period: editForm.reporting_period.trim(),
        description: editForm.description.trim(),
        award_amount: editForm.award_amount.trim(),
        start_date: editForm.start_date,
        end_date: editForm.end_date || null,
        status: editForm.status,
      })
      setShowEditGrant(false)
      setSuccessMsg('Grant updated successfully.')
      await loadAll()
    } catch (err: any) {
      const detail = err?.response?.data?.error?.details?.[0]?.message
      setEditGrantError(detail || err?.response?.data?.error?.message || 'Failed to update grant.')
    } finally {
      setSavingGrant(false)
    }
  }

  async function handleAddReceipt(e: React.FormEvent) {
    e.preventDefault()
    if (!orgId || !grantId) return
    setSavingReceipt(true)
    setReceiptError(null)
    setSuccessMsg(null)
    try {
      await receiptsApi.create(orgId, grantId, {
        amount: receiptForm.amount.trim(),
        received_date: receiptForm.received_date,
        reference_number: receiptForm.reference_number.trim() || undefined,
        funding_source_reference: receiptForm.funding_source_reference.trim() || undefined,
        description: receiptForm.description.trim() || undefined,
        idempotency_key: receiptForm.idempotency_key,
      })
      setShowAddReceipt(false)
      setReceiptForm({
        amount: '',
        received_date: '',
        reference_number: '',
        funding_source_reference: '',
        description: '',
        idempotency_key: newIdempotencyKey(),
      })
      setSuccessMsg('Funding receipt recorded successfully.')
      await loadAll()
    } catch (err: any) {
      const detail = err?.response?.data?.error?.details?.[0]?.message
      setReceiptError(detail || err?.response?.data?.error?.message || 'Failed to record funding receipt.')
    } finally {
      setSavingReceipt(false)
    }
  }

  async function handleAddAllocation(e: React.FormEvent) {
    e.preventDefault()
    if (!orgId || !grantId) return
    const category =
      allocForm.category === '__custom__'
        ? allocForm.custom_category.trim()
        : allocForm.category

    if (!category) {
      setAllocError('Please enter a category name.')
      return
    }
    setSavingAlloc(true)
    setAllocError(null)
    setSuccessMsg(null)
    try {
      await allocationsApi.create(orgId, grantId, {
        project_id: allocForm.project_id,
        category,
        allocated_amount: allocForm.allocated_amount.trim(),
        effective_date: allocForm.effective_date || undefined,
        notes: allocForm.notes.trim() || undefined,
      })
      setShowAddAlloc(false)
      setAllocForm((prev) => ({
        ...prev,
        custom_category: '',
        allocated_amount: '',
        effective_date: '',
        notes: '',
      }))
      setSuccessMsg('Budget allocation created successfully.')
      await loadAll()
    } catch (err: any) {
      const detail = err?.response?.data?.error?.details?.[0]?.message
      setAllocError(detail || err?.response?.data?.error?.message || 'Failed to create budget allocation.')
    } finally {
      setSavingAlloc(false)
    }
  }

  async function handleReviseAllocation(e: React.FormEvent) {
    e.preventDefault()
    if (!orgId || !reviseTarget) return
    setRevising(true)
    setReviseError(null)
    setSuccessMsg(null)
    try {
      await allocationsApi.revise(orgId, reviseTarget.id, {
        allocated_amount: reviseForm.allocated_amount.trim(),
        effective_date: reviseForm.effective_date || undefined,
        notes: reviseForm.notes.trim() || undefined,
      })
      setReviseTarget(null)
      setSuccessMsg('Budget allocation revised; previous version preserved in revision history.')
      await loadAll()
    } catch (err: any) {
      const detail = err?.response?.data?.error?.details?.[0]?.message
      setReviseError(detail || err?.response?.data?.error?.message || 'Failed to revise allocation.')
    } finally {
      setRevising(false)
    }
  }

  async function openHistory(alloc: BudgetAllocationDto) {
    if (!orgId) return
    setHistoryTarget(alloc)
    setLoadingHistory(true)
    try {
      const res = await allocationsApi.history(orgId, alloc.id)
      setHistoryRows(res.data)
    } catch {
      setHistoryRows([])
    } finally {
      setLoadingHistory(false)
    }
  }

  if (loading && !grant) {
    return (
      <div className="page-layout space-y-4">
        <LoadingSkeleton className="h-10 w-80" />
        <LoadingSkeleton className="h-36" />
      </div>
    )
  }

  if (error && !grant) {
    return (
      <div className="page-layout space-y-4">
        <Link to={`${basePath}/grants`} className="text-sm text-link hover:underline">
          ← Back to Grants
        </Link>
        <ErrorPanel message={error} />
      </div>
    )
  }

  if (!grant) return null

  const fs = grant.financial_summary

  const receiptColumns: Array<TableColumn<FundingReceiptDto>> = [
    {
      key: 'received_date',
      header: 'Received Date',
      render: (r) => <span className="font-medium whitespace-nowrap">{r.received_date}</span>,
    },
    {
      key: 'reference',
      header: 'Reference #',
      render: (r) => (
        <div>
          <p className="font-medium text-text-primary">{r.reference_number || '—'}</p>
          {r.funding_source_reference && (
            <p className="text-xs text-text-muted">Source ref: {r.funding_source_reference}</p>
          )}
        </div>
      ),
    },
    {
      key: 'description',
      header: 'Notes / Tranche Details',
      render: (r) => <span className="text-xs text-text-secondary">{r.description || '—'}</span>,
    },
    {
      key: 'amount',
      header: 'Amount Received (INR)',
      align: 'right',
      render: (r) => <span className="font-semibold text-success">{formatMoney(r.amount, r.currency || grant?.currency || 'INR')}</span>,
    },
    {
      key: 'evidence',
      header: 'Evidence',
      align: 'right',
      render: (r) => (
        <Button size="sm" variant="secondary" onClick={() => setReceiptEvidenceTarget(r)}>
          Evidence
        </Button>
      ),
    },
  ]

  const allocColumns: Array<TableColumn<BudgetAllocationDto>> = [
    {
      key: 'project',
      header: 'Project',
      render: (a) => (
        <Link to={`${basePath}/projects/${a.project_id}`} className="font-medium text-link hover:underline">
          {a.project_name || a.project_id}
        </Link>
      ),
    },
    {
      key: 'category',
      header: 'Category',
      render: (a) => <span className="font-medium">{a.category}</span>,
    },
    {
      key: 'effective_date',
      header: 'Effective Date',
      render: (a) => <span className="text-xs text-text-secondary">{a.effective_date}</span>,
    },
    {
      key: 'revision',
      header: 'Revision',
      render: (a) => <Badge label={`v${a.revision_number} CURRENT`} variant="success" />,
    },
    {
      key: 'amount',
      header: 'Allocated (INR)',
      align: 'right',
      render: (a) => <span className="font-semibold">{formatMoney(a.allocated_amount, grant?.currency || 'INR')}</span>,
    },
    {
      key: 'actions',
      header: 'Actions',
      align: 'right',
      render: (a) => (
        <div className="flex items-center justify-end gap-2">
          <Button variant="tertiary" size="sm" onClick={() => openHistory(a)}>
            History
          </Button>
          {canEdit && (
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                setReviseTarget(a)
                setReviseError(null)
                setReviseForm({
                  allocated_amount: a.allocated_amount,
                  effective_date: new Date().toISOString().slice(0, 10),
                  notes: '',
                })
              }}
            >
              Revise
            </Button>
          )}
        </div>
      ),
    },
  ]

  const comparisonChartData = [
    {
      name: grant.reporting_period || 'Grant Balance',
      awarded: fs.award_amount,
      received: fs.funds_received,
      allocated: fs.total_allocated,
      undisbursed: fs.undisbursed_award,
    },
  ]

  const categoryChartData = (allocSummary?.by_category ?? []).map((c) => ({
    name: c.category,
    allocated: c.allocated_amount,
  }))

  return (
    <div className="page-layout space-y-6">
      {/* Header */}
      <PageHeader className="flex flex-wrap items-start justify-between gap-4 border-b border-border-default pb-4">
        <div>
          <Link to={`${basePath}/grants`} className="text-xs font-medium text-link hover:underline">
            ← All Grants
          </Link>
          <div className="flex flex-wrap items-center gap-3 mt-1">
            <h1 className="text-h1 font-semibold text-text-primary">{grant.grant_name}</h1>
            <Badge
              label={grant.status.toUpperCase()}
              variant={grant.status === 'active' ? 'success' : 'default'}
            />
          </div>
          <p className="text-sm text-text-secondary mt-1">
            Funding Source: <strong className="text-text-primary">{grant.funding_source}</strong>
            {grant.sanction_reference ? ` · Sanction Ref: ${grant.sanction_reference}` : ''}
            {grant.reporting_period ? ` · ${grant.reporting_period}` : ''} · {grant.start_date} to{' '}
            {grant.end_date ?? 'Ongoing'}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button
            variant="secondary"
            size="sm"
            onClick={() =>
              void reportsApi.downloadCsv(
                `/organizations/${orgId}/grants/${grant.id}/export`,
                `grant_${grant.id}_summary.csv`
              )
            }
          >
            Export Summary (CSV)
          </Button>
          <Button
            variant="tertiary"
            size="sm"
            onClick={() =>
              void reportsApi.downloadJson(
                `/organizations/${orgId}/grants/${grant.id}/export`,
                `grant_${grant.id}_summary.json`
              )
            }
          >
            Export JSON
          </Button>
          {canEdit && (
            <>
              <Button variant="secondary" onClick={() => setShowEditGrant(true)}>
                Edit Grant
              </Button>
              <Button
                variant="primary"
                onClick={() => {
                  setReceiptForm({
                    amount: '',
                    received_date: new Date().toISOString().slice(0, 10),
                    reference_number: '',
                    funding_source_reference: '',
                    description: '',
                    idempotency_key: newIdempotencyKey(),
                  })
                  setReceiptError(null)
                  setShowAddReceipt(true)
                }}
              >
                + Record Receipt
              </Button>
            </>
          )}
        </div>
      </PageHeader>

      {successMsg && (
        <Alert variant="success" message={successMsg} onDismiss={() => setSuccessMsg(null)} />
      )}
      {error && <ErrorPanel message={error} />}

      {/* Financial Summary Tiles */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <FinancialMetricTile
          label="Awarded Grant Amount"
          amount={fs.award_amount}
          subtitle={
            Number(fs.award_amount) <= 0
              ? `Commitment unavailable from upstream source (${grant.currency})`
              : `Total ceiling (${grant.currency})${grant.funding_category ? ` · ${grant.funding_category.replace(/_/g, ' ')}` : ''}`
          }
          emphasis={Number(fs.award_amount) <= 0 ? 'warning' : 'default'}
        />
        <FinancialMetricTile
          label="Actual Funds Received"
          amount={fs.funds_received}
          subtitle={`${fs.receipt_count} recorded funding receipt(s)`}
          emphasis="primary"
        />
        <FinancialMetricTile
          label="Undisbursed Award"
          amount={fs.undisbursed_award}
          subtitle={fs.disbursement_gap != null ? `Disbursement gap: ${formatINR(fs.disbursement_gap)}` : 'Awarded minus funds received'}
          emphasis="warning"
        />
        <FinancialMetricTile
          label="Current Allocated Budget"
          amount={fs.total_allocated}
          subtitle={
            fs.unspent_balance != null
              ? `Unspent balance: ${formatINR(fs.unspent_balance)}${fs.evidence_coverage_pct ? ` · Evidence: ${fs.evidence_coverage_pct}%` : ''}`
              : `Unallocated award: ${formatINR(fs.unallocated_award)}`
          }
          emphasis="info"
        />
      </div>

      {/* Note on expenditure status when Phase 8 ledger is absent vs present */}
      {fs.expenditure_status === 'posted_records_available' && fs.recognized_expenditure != null ? (
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-h4 font-semibold text-text-primary">
              Recognized Expenditure &amp; Remaining Balances
            </h2>
            <Link
              to={`${basePath}/expenditures?grant_id=${grant.id}`}
              className="text-xs font-medium text-link hover:underline"
            >
              Inspect Grant Expenditure Ledger →
            </Link>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <FinancialMetricTile
              label="Recognized Expenditure"
              amount={fs.recognized_expenditure}
              subtitle={`${fs.posted_expenditure_count ?? 0} posted entry(ies) · ${
                fs.award_utilization_pct ? `${fs.award_utilization_pct}% of awarded` : '—'
              } · ${
                fs.received_utilization_pct ? `${fs.received_utilization_pct}% of received` : '—'
              }`}
              emphasis="primary"
            />
            <FinancialMetricTile
              label="Remaining Award"
              amount={fs.remaining_award}
              subtitle="Awarded grant minus recognized expenditure"
              emphasis="info"
            />
            <FinancialMetricTile
              label="Remaining Received Funds"
              amount={fs.remaining_received_funds}
              subtitle="Actual received minus recognized expenditure"
              emphasis="warning"
            />
          </div>
        </div>
      ) : (
        <Alert
          variant="info"
          message="Recognized expenditure is Not available (no posted expenditure entries recorded yet for this grant). Remaining award and cash-on-hand balances are computed once expenditure records exist."
        />
      )}

      {/* GrantTrace Reconciliation Summary Panel */}
      <Card
        title="GrantTrace Deterministic Reconciliation"
        subtitle="Versioned, explainable accounting checks on posted expenditures and balances"
      >
        <div className="flex flex-wrap items-center justify-between gap-4">
          {latestRun ? (
            <div className="space-y-1.5">
              <div className="flex flex-wrap items-center gap-2">
                <Badge
                  label={latestRun.status.toUpperCase()}
                  variant={
                    latestRun.status === 'completed'
                      ? 'success'
                      : latestRun.status === 'failed'
                      ? 'danger'
                      : 'info'
                  }
                />
                {latestRun.is_stale && <Badge label="STALE" variant="warning" />}
                <span className="text-sm font-medium text-text-primary">
                  {latestRun.finding_count} review candidate finding(s)
                </span>
                <span className="text-xs text-text-muted">
                  · Ruleset v{latestRun.ruleset_version} · Last evaluated{' '}
                  {new Date(latestRun.completed_at || latestRun.started_at).toLocaleString('en-IN')}
                </span>
              </div>
              {Object.keys(latestRun.findings_by_rule).length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {Object.entries(latestRun.findings_by_rule).map(([rc, cnt]) => (
                    <Badge key={rc} label={`${rc}: ${cnt}`} variant="warning" />
                  ))}
                </div>
              )}
            </div>
          ) : (
            <p className="text-sm text-text-secondary">
              No GrantTrace reconciliation run recorded yet for this grant.
            </p>
          )}
          <Link
            to={`${basePath}/grants/${grant.id}/reconciliations`}
            className="text-sm font-medium text-link hover:underline whitespace-nowrap"
          >
            Open GrantTrace Reconciliation →
          </Link>
        </div>
      </Card>

      {/* Tabs */}
      <div className="border-b border-border-default flex flex-wrap gap-2" role="tablist" aria-label="Grant management sections">
        {(
          [
            { id: 'overview', label: 'Financial Overview' },
            { id: 'receipts', label: `Funding Receipts (${fs.receipt_count})` },
            { id: 'allocations', label: `Budget Allocations (${allocations.length})` },
            { id: 'evidence', label: 'Grant Evidence' },
          ] as Array<{ id: GrantTab; label: string }>
        ).map((tab) => (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={activeTab === tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`px-4 py-2.5 text-sm font-medium border-b-2 transition-colors ${
              activeTab === tab.id
                ? 'border-brand-primary text-brand-primary'
                : 'border-transparent text-text-secondary hover:text-text-primary'
            }`}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {/* Tab 1: Overview */}
      {activeTab === 'overview' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <Card title="Grant Funding Comparison">
            <FinancialChart
              title="Awarded vs. Received vs. Allocated vs. Undisbursed"
              unitLabel="INR (₹)"
              periodLabel={grant.reporting_period || `${grant.start_date} – ${grant.end_date ?? 'Present'}`}
              data={comparisonChartData}
              series={[
                { key: 'awarded', label: 'Awarded', color: '#315F86' },
                { key: 'received', label: 'Funds Received', color: '#16675B' },
                { key: 'allocated', label: 'Allocated Budget', color: '#72618D' },
                { key: 'undisbursed', label: 'Undisbursed Award', color: '#8B6A35' },
              ]}
            />
          </Card>
          <Card title="Grant Metadata & Purpose">
            <dl className="space-y-3 text-sm">
              <div>
                <dt className="text-xs font-semibold text-text-muted uppercase">Funding Source</dt>
                <dd className="text-text-primary mt-0.5">{grant.funding_source}</dd>
              </div>
              <div>
                <dt className="text-xs font-semibold text-text-muted uppercase">Sanction / Reference ID</dt>
                <dd className="text-text-primary mt-0.5">{grant.sanction_reference || 'Not provided'}</dd>
              </div>
              <div>
                <dt className="text-xs font-semibold text-text-muted uppercase">Grant Period &amp; Reporting Period</dt>
                <dd className="text-text-primary mt-0.5">
                  {grant.start_date} to {grant.end_date ?? 'Ongoing'}
                  {grant.reporting_period ? ` (${grant.reporting_period})` : ''}
                </dd>
              </div>
              <div>
                <dt className="text-xs font-semibold text-text-muted uppercase">Description &amp; Terms</dt>
                <dd className="text-text-primary mt-0.5 whitespace-pre-line">
                  {grant.description || 'No description provided.'}
                </dd>
              </div>
            </dl>
          </Card>
        </div>
      )}

      {/* Tab 2: Funding Receipts */}
      {activeTab === 'receipts' && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-h3 font-semibold text-text-primary">Funding Receipts</h2>
              <p className="text-xs text-text-secondary">
                Awarded:{' '}
                <strong>
                  {Number(fs.award_amount) <= 0
                    ? `Unavailable (${grant.currency})`
                    : formatMoney(fs.award_amount, grant.currency)}
                </strong>{' '}
                · Received:{' '}
                <strong className="text-success">{formatMoney(fs.funds_received, grant.currency)}</strong> · Undisbursed:{' '}
                <strong>{formatMoney(fs.undisbursed_award, grant.currency)}</strong>
              </p>
            </div>
            {canEdit && (
              <Button
                variant="primary"
                onClick={() => {
                  setReceiptForm({
                    amount: '',
                    received_date: new Date().toISOString().slice(0, 10),
                    reference_number: '',
                    funding_source_reference: '',
                    description: '',
                    idempotency_key: newIdempotencyKey(),
                  })
                  setReceiptError(null)
                  setShowAddReceipt(true)
                }}
              >
                + Record Funding Receipt
              </Button>
            )}
          </div>

          <DataTable
            caption="Grant Funding Receipts History"
            unitLabel="INR (₹)"
            periodLabel={grant.reporting_period || undefined}
            columns={receiptColumns}
            rows={receipts}
            keyExtractor={(r) => r.id}
            emptyMessage="No funding receipts have been recorded for this grant yet."
          />
          <Pagination
            page={receiptsMeta.page}
            pageSize={receiptsMeta.page_size}
            total={receiptsMeta.total}
            totalPages={receiptsMeta.total_pages}
            onPageChange={(p) => setReceiptsMeta((prev) => ({ ...prev, page: p }))}
          />
        </div>
      )}

      {/* Tab 3: Budget Allocations */}
      {activeTab === 'allocations' && (
        <div className="space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <h2 className="text-h3 font-semibold text-text-primary">Current Budget Allocations</h2>
              <p className="text-xs text-text-secondary">
                Current versioned allocations across projects and expenditure categories. Revisions preserve immutable history.
              </p>
            </div>
            {canEdit && (
              <Button
                variant="primary"
                disabled={projects.length === 0}
                onClick={() => {
                  setAllocError(null)
                  setAllocForm((prev) => ({
                    ...prev,
                    project_id: prev.project_id || projects[0]?.id || '',
                    effective_date: new Date().toISOString().slice(0, 10),
                  }))
                  setShowAddAlloc(true)
                }}
              >
                + Allocate Budget
              </Button>
            )}
          </div>

          {projects.length === 0 && canEdit && (
            <Alert
              variant="warning"
              message="Create at least one project in the Projects tab before adding project budget allocations."
            />
          )}

          <DataTable
            caption="Current Project & Category Budget Allocations"
            unitLabel="INR (₹)"
            periodLabel={grant.reporting_period || undefined}
            columns={allocColumns}
            rows={allocations}
            keyExtractor={(a) => a.id}
            emptyMessage="No budget allocations have been created for this grant yet."
          />

          {categoryChartData.length > 0 && (
            <Card title="Category-wise Allocation Breakdown (Current Versions)">
              <FinancialChart
                title="Current Allocated Budget by Expenditure Category"
                unitLabel="INR (₹)"
                data={categoryChartData}
                series={[{ key: 'allocated', label: 'Allocated Budget', color: '#16675B' }]}
              />
            </Card>
          )}
        </div>
      )}

      {/* Tab 4: Grant Evidence */}
      {activeTab === 'evidence' && (
        <EntityEvidenceSection
          orgId={orgId}
          targetType="grant"
          targetId={grant.id}
          targetLabel={grant.grant_name}
          canEdit={canEdit}
          basePath={basePath}
        />
      )}

      {/* Modal: Funding Receipt Supporting Evidence */}
      <Modal
        isOpen={Boolean(receiptEvidenceTarget)}
        onClose={() => setReceiptEvidenceTarget(null)}
        title={
          receiptEvidenceTarget
            ? `Receipt Evidence · ${receiptEvidenceTarget.reference_number || receiptEvidenceTarget.received_date}`
            : 'Receipt Evidence'
        }
        maxWidthClass="max-w-3xl"
      >
        {receiptEvidenceTarget && (
          <EntityEvidenceSection
            orgId={orgId}
            targetType="funding_receipt"
            targetId={receiptEvidenceTarget.id}
            targetLabel={`Receipt ${receiptEvidenceTarget.reference_number || receiptEvidenceTarget.received_date} (${formatINR(receiptEvidenceTarget.amount)})`}
            canEdit={canEdit}
            basePath={basePath}
          />
        )}
      </Modal>

      {/* Modal: Edit Grant */}
      <Modal
        isOpen={showEditGrant}
        title="Edit Grant"
        onClose={() => setShowEditGrant(false)}
        maxWidthClass="max-w-2xl"
      >
        <form onSubmit={handleSaveGrant} className="space-y-4">
          {editGrantError && <Alert variant="danger" message={editGrantError} />}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="md:col-span-2">
              <Input
                id="edit-grant-name"
                label="Grant Name"
                required
                value={editForm.grant_name}
                onChange={(e) => setEditForm({ ...editForm, grant_name: e.target.value })}
              />
            </div>
            <Input
              id="edit-grant-source"
              label="Funding Source"
              required
              value={editForm.funding_source}
              onChange={(e) => setEditForm({ ...editForm, funding_source: e.target.value })}
            />
            <Input
              id="edit-grant-ref"
              label="Sanction Reference"
              value={editForm.sanction_reference}
              onChange={(e) => setEditForm({ ...editForm, sanction_reference: e.target.value })}
            />
            <Input
              id="edit-grant-award"
              label="Award Amount"
              required
              currencyPrefix
              inputMode="decimal"
              value={editForm.award_amount}
              onChange={(e) => setEditForm({ ...editForm, award_amount: e.target.value })}
            />
            <Input
              id="edit-grant-period"
              label="Reporting Period"
              value={editForm.reporting_period}
              onChange={(e) => setEditForm({ ...editForm, reporting_period: e.target.value })}
            />
            <Input
              id="edit-grant-start"
              label="Start Date"
              type="date"
              required
              value={editForm.start_date}
              onChange={(e) => setEditForm({ ...editForm, start_date: e.target.value })}
            />
            <Input
              id="edit-grant-end"
              label="End Date"
              type="date"
              value={editForm.end_date}
              onChange={(e) => setEditForm({ ...editForm, end_date: e.target.value })}
            />
            <Select
              id="edit-grant-status"
              label="Status"
              value={editForm.status}
              onChange={(e) => setEditForm({ ...editForm, status: e.target.value })}
            >
              <option value="draft">Draft</option>
              <option value="active">Active</option>
              <option value="completed">Completed</option>
              <option value="closed">Closed</option>
            </Select>
            <div className="md:col-span-2">
              <Textarea
                id="edit-grant-desc"
                label="Description"
                value={editForm.description}
                onChange={(e) => setEditForm({ ...editForm, description: e.target.value })}
              />
            </div>
          </div>
          <div className="flex justify-end gap-3 pt-4 border-t border-border-default">
            <Button variant="secondary" onClick={() => setShowEditGrant(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" isLoading={savingGrant} loadingText="Saving…">
              Save Changes
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal: Record Funding Receipt */}
      <Modal
        isOpen={showAddReceipt}
        title="Record Funding Receipt"
        description="Log actual funds received against this grant. Posted receipts are immutable and audited."
        onClose={() => setShowAddReceipt(false)}
      >
        <form onSubmit={handleAddReceipt} className="space-y-4">
          {receiptError && <Alert variant="danger" message={receiptError} />}
          <Input
            id="receipt-amount"
            label="Receipt Amount"
            required
            currencyPrefix
            inputMode="decimal"
            value={receiptForm.amount}
            onChange={(e) => setReceiptForm({ ...receiptForm, amount: e.target.value })}
            placeholder="500000.00"
            hint="Must be strictly greater than 0.00 INR"
          />
          <Input
            id="receipt-date"
            label="Received Date"
            type="date"
            required
            value={receiptForm.received_date}
            onChange={(e) => setReceiptForm({ ...receiptForm, received_date: e.target.value })}
          />
          <Input
            id="receipt-ref"
            label="Transaction / UTR / Bank Reference"
            value={receiptForm.reference_number}
            onChange={(e) => setReceiptForm({ ...receiptForm, reference_number: e.target.value })}
            placeholder="e.g. NEFT-2026-0091"
          />
          <Input
            id="receipt-src-ref"
            label="Funding Source Disbursal Reference"
            value={receiptForm.funding_source_reference}
            onChange={(e) =>
              setReceiptForm({ ...receiptForm, funding_source_reference: e.target.value })
            }
            placeholder="e.g. Tranche 2 Sanction Letter"
          />
          <Textarea
            id="receipt-desc"
            label="Description / Tranche Notes"
            value={receiptForm.description}
            onChange={(e) => setReceiptForm({ ...receiptForm, description: e.target.value })}
          />
          <p className="text-[11px] text-text-muted font-mono">
            Idempotency protection active ({receiptForm.idempotency_key.slice(0, 18)}…)
          </p>
          <div className="flex justify-end gap-3 pt-4 border-t border-border-default">
            <Button variant="secondary" onClick={() => setShowAddReceipt(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" isLoading={savingReceipt} loadingText="Recording…">
              Record Receipt
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal: Create Budget Allocation */}
      <Modal
        isOpen={showAddAlloc}
        title="Allocate Budget to Project & Category"
        description="Creates Revision v1 for this project and expenditure category."
        onClose={() => setShowAddAlloc(false)}
      >
        <form onSubmit={handleAddAllocation} className="space-y-4">
          {allocError && <Alert variant="danger" message={allocError} />}
          <Select
            id="alloc-project"
            label="Project"
            required
            value={allocForm.project_id}
            onChange={(e) => setAllocForm({ ...allocForm, project_id: e.target.value })}
          >
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name} ({p.status})
              </option>
            ))}
          </Select>
          <Select
            id="alloc-category"
            label="Expenditure Category"
            required
            value={allocForm.category}
            onChange={(e) => setAllocForm({ ...allocForm, category: e.target.value })}
          >
            {DEFAULT_CATEGORIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
            <option value="__custom__">Other (specify custom category)</option>
          </Select>
          {allocForm.category === '__custom__' && (
            <Input
              id="alloc-custom-cat"
              label="Custom Category Name"
              required
              value={allocForm.custom_category}
              onChange={(e) => setAllocForm({ ...allocForm, custom_category: e.target.value })}
              placeholder="e.g. Community Outreach"
            />
          )}
          <Input
            id="alloc-amount"
            label="Allocated Amount"
            required
            currencyPrefix
            inputMode="decimal"
            value={allocForm.allocated_amount}
            onChange={(e) => setAllocForm({ ...allocForm, allocated_amount: e.target.value })}
            placeholder="250000.00"
          />
          <Input
            id="alloc-effective-date"
            label="Effective Date"
            type="date"
            value={allocForm.effective_date}
            onChange={(e) => setAllocForm({ ...allocForm, effective_date: e.target.value })}
          />
          <Textarea
            id="alloc-notes"
            label="Allocation Notes"
            value={allocForm.notes}
            onChange={(e) => setAllocForm({ ...allocForm, notes: e.target.value })}
          />
          <div className="flex justify-end gap-3 pt-4 border-t border-border-default">
            <Button variant="secondary" onClick={() => setShowAddAlloc(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" isLoading={savingAlloc} loadingText="Saving…">
              Create Allocation
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal: Revise Allocation */}
      <Modal
        isOpen={Boolean(reviseTarget)}
        title="Revise Budget Allocation"
        description={
          reviseTarget
            ? `Creates Revision v${reviseTarget.revision_number + 1} for ${reviseTarget.project_name} (${reviseTarget.category}). Revision v${reviseTarget.revision_number} will remain preserved in history.`
            : undefined
        }
        onClose={() => setReviseTarget(null)}
      >
        {reviseTarget && (
          <form onSubmit={handleReviseAllocation} className="space-y-4">
            {reviseError && <Alert variant="danger" message={reviseError} />}
            <div className="p-3 bg-surface-subtle rounded border border-border-default text-xs text-text-secondary">
              Current Amount (v{reviseTarget.revision_number}):{' '}
              <strong className="text-text-primary">{formatINR(reviseTarget.allocated_amount)}</strong>
            </div>
            <Input
              id="revise-amount"
              label="New Allocated Amount"
              required
              currencyPrefix
              inputMode="decimal"
              value={reviseForm.allocated_amount}
              onChange={(e) => setReviseForm({ ...reviseForm, allocated_amount: e.target.value })}
            />
            <Input
              id="revise-date"
              label="Effective Date"
              type="date"
              value={reviseForm.effective_date}
              onChange={(e) => setReviseForm({ ...reviseForm, effective_date: e.target.value })}
            />
            <Textarea
              id="revise-notes"
              label="Revision Reason / Notes"
              value={reviseForm.notes}
              onChange={(e) => setReviseForm({ ...reviseForm, notes: e.target.value })}
              placeholder="Explain why the budget allocation is being revised..."
            />
            <div className="flex justify-end gap-3 pt-4 border-t border-border-default">
              <Button variant="secondary" onClick={() => setReviseTarget(null)}>
                Cancel
              </Button>
              <Button type="submit" variant="primary" isLoading={revising} loadingText="Revising…">
                Confirm Revision v{reviseTarget.revision_number + 1}
              </Button>
            </div>
          </form>
        )}
      </Modal>

      {/* Modal: Allocation Revision History */}
      <Modal
        isOpen={Boolean(historyTarget)}
        title="Allocation Revision History"
        description={
          historyTarget
            ? `${historyTarget.project_name ?? ''} · Category: ${historyTarget.category}`
            : undefined
        }
        onClose={() => setHistoryTarget(null)}
        maxWidthClass="max-w-2xl"
      >
        {loadingHistory ? (
          <LoadingSkeleton className="h-24" />
        ) : (
          <div className="space-y-3">
            {historyRows.map((rev) => (
              <div
                key={rev.id}
                className={`p-4 rounded-lg border ${
                  rev.is_current
                    ? 'border-brand-primary bg-brand-soft/40'
                    : 'border-border-default bg-surface-subtle/40'
                }`}
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-semibold text-sm text-text-primary">
                      Revision v{rev.revision_number}
                    </span>
                    <Badge
                      label={rev.is_current ? 'CURRENT' : 'SUPERSEDED'}
                      variant={rev.is_current ? 'success' : 'default'}
                    />
                  </div>
                  <span className="font-semibold font-tabular text-text-primary">
                    {formatINR(rev.allocated_amount)}
                  </span>
                </div>
                <p className="text-xs text-text-secondary mt-1">
                  Effective: {rev.effective_date} · Recorded:{' '}
                  {new Date(rev.created_at).toLocaleString('en-IN')}
                </p>
                {rev.notes && <p className="text-xs text-text-primary mt-1.5">{rev.notes}</p>}
              </div>
            ))}
          </div>
        )}
      </Modal>
    </div>
  )
}
