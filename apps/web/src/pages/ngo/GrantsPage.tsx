import { PageHeader } from '@/components/PageHeader'
import { useEffect, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import { grantsApi, type GrantDto } from '@/lib/api'
import { useAuth } from '@/features/auth/AuthContext'
import { canManageNgoFinance, formatMoney } from '@/lib/permissions'
import { Alert } from '@/components/Alert'
import { Badge } from '@/components/Badge'
import { Button } from '@/components/Button'
import { DataTable, type TableColumn } from '@/components/DataTable'
import { EmptyState } from '@/components/EmptyState'
import { ErrorPanel } from '@/components/ErrorPanel'
import { Input, Select, Textarea } from '@/components/FormField'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import { Modal } from '@/components/Modal'
import { Pagination } from '@/components/Pagination'

function grantBadgeVariant(status: string): 'default' | 'success' | 'warning' | 'danger' | 'info' {
  switch (status) {
    case 'active':
      return 'success'
    case 'draft':
      return 'info'
    case 'completed':
      return 'default'
    case 'closed':
      return 'danger'
    default:
      return 'default'
  }
}

export function GrantsPage() {
  const { organizationId } = useParams<{ organizationId: string }>()
  const location = useLocation()
  const { user } = useAuth()
  const orgId = organizationId || user?.organization_memberships?.[0]?.organization_id || ''
  const isReviewerRoute = location.pathname.startsWith('/review')
  const basePath = isReviewerRoute ? `/review/organizations/${orgId}` : `/dashboard/${orgId}`
  const canEdit = !isReviewerRoute && canManageNgoFinance(user, orgId)

  const [grants, setGrants] = useState<GrantDto[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  const [search, setSearch] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [periodFilter, setPeriodFilter] = useState('')
  const [categoryFilter, setCategoryFilter] = useState('')
  const [fyFilter, setFyFilter] = useState('')
  const [page, setPage] = useState(1)
  const [meta, setMeta] = useState({ page: 1, page_size: 20, total: 0, total_pages: 0 })

  const [showCreate, setShowCreate] = useState(false)
  const [submitting, setSubmitting] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [form, setForm] = useState({
    grant_name: '',
    funding_source: '',
    sanction_reference: '',
    reporting_period: '',
    description: '',
    award_amount: '',
    start_date: '',
    end_date: '',
    status: 'active' as 'draft' | 'active',
  })

  useEffect(() => {
    if (!orgId) {
      setError('No organization context available.')
      setLoading(false)
      return
    }
    loadGrants()
  }, [orgId, page, statusFilter, periodFilter, categoryFilter, fyFilter, search])

  async function loadGrants() {
    setLoading(true)
    setError(null)
    try {
      const res = await grantsApi.list(orgId, {
        search: search.trim() || undefined,
        status: statusFilter || undefined,
        reporting_period: periodFilter.trim() || undefined,
        funding_category: categoryFilter || undefined,
        financial_year: fyFilter.trim() || undefined,
        page,
        page_size: 20,
      })
      setGrants(res.data)
      if (res.meta) setMeta(res.meta)
    } catch (err: any) {
      setError(err?.response?.data?.error?.message || 'Could not load grants.')
    } finally {
      setLoading(false)
    }
  }

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault()
    if (!orgId) return
    if (form.end_date && form.start_date && form.end_date < form.start_date) {
      setFormError('Grant end date cannot be earlier than start date.')
      return
    }

    setSubmitting(true)
    setFormError(null)
    setSuccessMsg(null)
    try {
      await grantsApi.create(orgId, {
        grant_name: form.grant_name.trim(),
        funding_source: form.funding_source.trim(),
        sanction_reference: form.sanction_reference.trim() || undefined,
        reporting_period: form.reporting_period.trim() || undefined,
        description: form.description.trim() || undefined,
        award_amount: form.award_amount.trim(),
        currency: 'INR',
        start_date: form.start_date,
        end_date: form.end_date || null,
        status: form.status,
      })
      setShowCreate(false)
      setForm({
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
      setSuccessMsg('Grant recorded successfully.')
      setPage(1)
      await loadGrants()
    } catch (err: any) {
      const detail = err?.response?.data?.error?.details?.[0]?.message
      setFormError(detail || err?.response?.data?.error?.message || 'Failed to create grant.')
    } finally {
      setSubmitting(false)
    }
  }

  const columns: Array<TableColumn<GrantDto>> = [
    {
      key: 'grant_name',
      header: 'Grant & Funding Source',
      render: (g) => (
        <div>
          <Link to={`${basePath}/grants/${g.id}`} className="font-medium text-link hover:underline">
            {g.grant_name}
          </Link>
          <p className="text-xs text-text-muted mt-0.5">
            {g.funding_source}
            {g.sanction_reference ? ` · Ref: ${g.sanction_reference}` : ''}
          </p>
        </div>
      ),
    },
    {
      key: 'period',
      header: 'Period',
      render: (g) => (
        <div className="text-xs text-text-secondary">
          <p>{g.reporting_period || 'Custom Period'}</p>
          <p className="text-text-muted">
            {g.start_date} → {g.end_date ?? 'Ongoing'}
          </p>
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Status & Category',
      render: (g) => (
        <div className="space-y-1">
          <Badge label={g.status.toUpperCase()} variant={grantBadgeVariant(g.status)} />
          {g.funding_category && (
            <p className="text-[11px] text-text-muted">{g.funding_category.replace(/_/g, ' ')}</p>
          )}
        </div>
      ),
    },
    {
      key: 'award_amount',
      header: 'Awarded',
      align: 'right',
      render: (g) =>
        Number(g.award_amount) <= 0 ? (
          <div className="space-y-0.5 text-right">
            <Badge label="Commitment Unavailable" variant="warning" />
            <p className="text-[11px] text-text-muted">{formatMoney(g.award_amount, g.currency)}</p>
          </div>
        ) : (
          <span className="font-medium">{formatMoney(g.award_amount, g.currency)}</span>
        ),
    },
    {
      key: 'funds_received',
      header: 'Received',
      align: 'right',
      render: (g) => <span>{formatMoney(g.funds_received ?? '0.00', g.currency)}</span>,
    },
    {
      key: 'total_allocated',
      header: 'Allocated',
      align: 'right',
      render: (g) => <span>{formatMoney(g.total_allocated ?? '0.00', g.currency)}</span>,
    },
    {
      key: 'undisbursed',
      header: 'Undisbursed',
      align: 'right',
      render: (g) => (
        <span className="text-text-secondary">{formatMoney(g.undisbursed_award ?? '0.00', g.currency)}</span>
      ),
    },
    {
      key: 'action',
      header: 'Manage',
      align: 'right',
      render: (g) => (
        <Link to={`${basePath}/grants/${g.id}`} className="text-xs font-medium text-link hover:underline">
          Open →
        </Link>
      ),
    },
  ]

  return (
    <div className="page-layout space-y-6">
      <PageHeader className="flex flex-wrap items-center justify-between gap-4 border-b border-border-default pb-4">
        <div>
          <h1 className="text-h1 font-semibold text-text-primary">Grants &amp; Funding</h1>
          <p className="mt-1 text-sm text-text-secondary">
            Track grant awards, actual funds received, undisbursed balances, and project budget allocations across explicit currencies.
          </p>
        </div>
        {canEdit && (
          <Button variant="primary" onClick={() => setShowCreate(true)}>
            + Record Grant
          </Button>
        )}
      </PageHeader>

      <Alert
        variant="info"
        message="Grant awards represent funding ceilings and are kept strictly separate from actual funds received. Recording a grant does not imply government approval or execute fund transfers."
      />

      {successMsg && (
        <Alert variant="success" message={successMsg} onDismiss={() => setSuccessMsg(null)} />
      )}
      {error && <ErrorPanel message={error} />}

      {/* Filters */}
      <div className="bg-surface-card border border-border-default rounded-lg p-4 grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-6 gap-3">
        <Input
          id="grant-search"
          label="Search grants"
          placeholder="Name, donor, sanction ref…"
          value={search}
          onChange={(e) => {
            setPage(1)
            setSearch(e.target.value)
          }}
        />
        <Input
          id="grant-fy-filter"
          label="Financial Year"
          placeholder="e.g. FY 2025-26"
          value={fyFilter}
          onChange={(e) => {
            setPage(1)
            setFyFilter(e.target.value)
          }}
        />
        <Select
          id="grant-category-filter"
          label="Funding Category"
          value={categoryFilter}
          onChange={(e) => {
            setPage(1)
            setCategoryFilter(e.target.value)
          }}
        >
          <option value="">All categories</option>
          <option value="indian_gov_grant">Indian Govt Grant</option>
          <option value="csr">Corporate CSR</option>
          <option value="domestic_philanthropy">Domestic Philanthropy</option>
          <option value="international_development">International Development</option>
          <option value="other">Other</option>
        </Select>
        <Input
          id="grant-period-filter"
          label="Reporting period"
          placeholder="e.g. FY2026-27"
          value={periodFilter}
          onChange={(e) => {
            setPage(1)
            setPeriodFilter(e.target.value)
          }}
        />
        <Select
          id="grant-status-filter"
          label="Status"
          value={statusFilter}
          onChange={(e) => {
            setPage(1)
            setStatusFilter(e.target.value)
          }}
        >
          <option value="">All statuses</option>
          <option value="draft">Draft</option>
          <option value="active">Active</option>
          <option value="completed">Completed</option>
          <option value="closed">Closed</option>
        </Select>
        <div className="flex items-end">
          <Button
            variant="secondary"
            className="w-full"
            onClick={() => {
              setSearch('')
              setPeriodFilter('')
              setStatusFilter('')
              setCategoryFilter('')
              setFyFilter('')
              setPage(1)
            }}
          >
            Reset Filters
          </Button>
        </div>
      </div>

      {loading ? (
        <div className="space-y-3">
          <LoadingSkeleton className="h-12" />
          <LoadingSkeleton className="h-12" />
        </div>
      ) : error && grants.length === 0 ? null : grants.length === 0 ? (
        <div className="bg-surface-card border border-border-default rounded-lg">
          <EmptyState
            title="No grants added yet"
            description="Record a grant to track funding receipts and allocate budgets across projects."
          />
        </div>
      ) : (
        <div className="space-y-4">
          <DataTable
            caption="Organization Grants Ledger"
            unitLabel="INR (₹)"
            columns={columns}
            rows={grants}
            keyExtractor={(g) => g.id}
          />
          <Pagination
            page={meta.page}
            pageSize={meta.page_size}
            total={meta.total}
            totalPages={meta.total_pages}
            onPageChange={setPage}
          />
        </div>
      )}

      {/* Create Grant Modal */}
      <Modal
        isOpen={showCreate}
        title="Record New Grant"
        description="Enter exact awarded amount in Indian Rupees (INR). Self-declared until supported by authorized evidence."
        onClose={() => setShowCreate(false)}
        maxWidthClass="max-w-2xl"
      >
        <form onSubmit={handleCreate} className="space-y-4">
          {formError && <Alert variant="danger" message={formError} />}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="md:col-span-2">
              <Input
                id="create-grant-name"
                label="Grant Name"
                required
                value={form.grant_name}
                onChange={(e) => setForm({ ...form, grant_name: e.target.value })}
                placeholder="e.g. Rural Drinking Water Grant 2026"
              />
            </div>
            <Input
              id="create-grant-source"
              label="Funding Source / Donor"
              required
              value={form.funding_source}
              onChange={(e) => setForm({ ...form, funding_source: e.target.value })}
              placeholder="e.g. CSR Foundation / Consortium"
            />
            <Input
              id="create-grant-ref"
              label="Sanction / Reference ID"
              value={form.sanction_reference}
              onChange={(e) => setForm({ ...form, sanction_reference: e.target.value })}
              placeholder="e.g. CSR-2026-041"
            />
            <Input
              id="create-grant-award"
              label="Awarded Amount"
              required
              currencyPrefix
              inputMode="decimal"
              value={form.award_amount}
              onChange={(e) => setForm({ ...form, award_amount: e.target.value })}
              placeholder="1200000.00"
              hint="Exact decimal amount in INR (max 2 decimal places)"
            />
            <Input
              id="create-grant-period"
              label="Reporting Period"
              value={form.reporting_period}
              onChange={(e) => setForm({ ...form, reporting_period: e.target.value })}
              placeholder="e.g. FY2026-27"
            />
            <Input
              id="create-grant-start"
              label="Start Date"
              type="date"
              required
              value={form.start_date}
              onChange={(e) => setForm({ ...form, start_date: e.target.value })}
            />
            <Input
              id="create-grant-end"
              label="End Date"
              type="date"
              value={form.end_date}
              onChange={(e) => setForm({ ...form, end_date: e.target.value })}
            />
            <Select
              id="create-grant-status"
              label="Initial Status"
              value={form.status}
              onChange={(e) => setForm({ ...form, status: e.target.value as 'draft' | 'active' })}
            >
              <option value="active">Active</option>
              <option value="draft">Draft</option>
            </Select>
            <div className="md:col-span-2">
              <Textarea
                id="create-grant-description"
                label="Purpose & Conditions"
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
                placeholder="Grant scope, utilization terms, and reporting requirements..."
              />
            </div>
          </div>
          <div className="flex justify-end gap-3 pt-4 border-t border-border-default">
            <Button variant="secondary" onClick={() => setShowCreate(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" isLoading={submitting} loadingText="Saving…">
              Record Grant
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
