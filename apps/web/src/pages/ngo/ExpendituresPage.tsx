import { PageHeader } from '@/components/PageHeader'
import { useEffect, useState } from 'react'
import { Link, useLocation, useParams, useSearchParams } from 'react-router-dom'
import {
  expendituresApi,
  grantsApi,
  projectsApi,
  type ExpenditureDto,
  type ExpenditureLedgerSummaryDto,
  type GrantDto,
  type ProjectDto,
} from '@/lib/api'
import { useAuth } from '@/features/auth/AuthContext'
import { canManageNgoFinance, formatMoney, getNgoMemberships } from '@/lib/permissions'
import { Alert } from '@/components/Alert'
import { Badge } from '@/components/Badge'
import { Button } from '@/components/Button'
import { Card } from '@/components/Card'
import { DataTable, type TableColumn } from '@/components/DataTable'
import { EmptyState } from '@/components/EmptyState'
import { ErrorPanel } from '@/components/ErrorPanel'
import { FinancialMetricTile } from '@/components/FinancialMetricTile'
import { Input, Select, Textarea } from '@/components/FormField'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import { Modal } from '@/components/Modal'
import { Pagination } from '@/components/Pagination'

const CATEGORIES = ['Infrastructure', 'Equipment', 'Monitoring', 'Training', 'Operations']

export function expenditureStatusBadgeVariant(
  status: string
): 'default' | 'success' | 'warning' | 'danger' | 'info' {
  switch (status) {
    case 'posted':
      return 'success'
    case 'draft':
      return 'info'
    case 'superseded':
      return 'warning'
    case 'void':
      return 'danger'
    default:
      return 'default'
  }
}

function newIdempotencyKey(): string {
  return `exp-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`
}

export function ExpendituresPage() {
  const { organizationId } = useParams<{ organizationId: string }>()
  const [searchParams] = useSearchParams()
  const location = useLocation()
  const { user } = useAuth()
  const isReviewerRoute = location.pathname.startsWith('/review/')
  const memberships = getNgoMemberships(user)
  const orgId = organizationId ?? memberships[0]?.organization_id ?? ''
  const basePath = isReviewerRoute ? `/review/organizations/${orgId}` : `/dashboard/${orgId}`
  const canWrite = !isReviewerRoute && canManageNgoFinance(user, orgId)

  const [items, setItems] = useState<ExpenditureDto[]>([])
  const [summary, setSummary] = useState<ExpenditureLedgerSummaryDto | null>(null)
  const [meta, setMeta] = useState({ page: 1, page_size: 20, total: 0, total_pages: 0 })
  const [grants, setGrants] = useState<GrantDto[]>([])
  const [projects, setProjects] = useState<ProjectDto[]>([])

  // Filters
  const [search, setSearch] = useState('')
  const [grantFilter, setGrantFilter] = useState(searchParams.get('grant_id') ?? '')
  const [projectFilter, setProjectFilter] = useState(searchParams.get('project_id') ?? '')
  const [categoryFilter, setCategoryFilter] = useState('')
  const [statusFilter, setStatusFilter] = useState('')
  const [fyFilter, setFyFilter] = useState('')
  const [paymentMethodFilter, setPaymentMethodFilter] = useState('')
  const [sortBy, setSortBy] = useState<'expense_date_desc' | 'expense_date_asc' | 'amount_desc' | 'amount_asc'>('expense_date_desc')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')

  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  // Create Modal
  const [showCreate, setShowCreate] = useState(false)
  const [saving, setSaving] = useState(false)
  const [formError, setFormError] = useState<string | null>(null)
  const [form, setForm] = useState({
    grant_id: '',
    project_id: '',
    transaction_reference: '',
    invoice_reference: '',
    expense_date: new Date().toISOString().slice(0, 10),
    category: 'Infrastructure',
    custom_category: '',
    amount: '',
    description: '',
    status: 'draft' as 'draft' | 'posted',
    idempotency_key: newIdempotencyKey(),
  })

  const loadLedger = async (pageOverride?: number) => {
    if (!orgId) return
    setLoading(true)
    setError(null)
    try {
      const res = await expendituresApi.list(orgId, {
        search: search.trim() || undefined,
        grant_id: grantFilter || undefined,
        project_id: projectFilter || undefined,
        category: categoryFilter || undefined,
        status: statusFilter || undefined,
        financial_year: fyFilter.trim() || undefined,
        payment_method: paymentMethodFilter || undefined,
        sort_by: sortBy,
        start_date: startDate || undefined,
        end_date: endDate || undefined,
        page: pageOverride ?? meta.page,
        page_size: meta.page_size,
      })
      setItems(res.data)
      setSummary(res.summary)
      if (res.meta) setMeta(res.meta)
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(apiErr || 'Unable to load expenditure ledger.')
    } finally {
      setLoading(false)
    }
  }

  const handleExportCsv = async () => {
    if (!orgId) return
    try {
      const blob = await expendituresApi.exportCsv(orgId, {
        grant_id: grantFilter || undefined,
        financial_year: fyFilter.trim() || undefined,
        status: statusFilter || undefined,
      })
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `expenditures-${orgId}.csv`
      a.click()
      URL.revokeObjectURL(url)
    } catch {
      setError('Unable to export expenditure ledger CSV.')
    }
  }

  useEffect(() => {
    if (!orgId) return
    void Promise.all([
      grantsApi.list(orgId, { page_size: 100 }).then((r) => setGrants(r.data)),
      projectsApi.list(orgId, { page_size: 100 }).then((r) => setProjects(r.data)),
    ]).catch((err: unknown) => {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError((prev) => prev || apiErr || 'Unable to load grants and projects for filtering.')
    })
  }, [orgId])

  useEffect(() => {
    void loadLedger(1)
  }, [orgId, grantFilter, projectFilter, categoryFilter, statusFilter, fyFilter, paymentMethodFilter, sortBy])

  const openCreateModal = (initialStatus: 'draft' | 'posted') => {
    setFormError(null)
    setForm({
      grant_id: grantFilter || grants[0]?.id || '',
      project_id: projectFilter || projects[0]?.id || '',
      transaction_reference: '',
      invoice_reference: '',
      expense_date: new Date().toISOString().slice(0, 10),
      category: 'Infrastructure',
      custom_category: '',
      amount: '',
      description: '',
      status: initialStatus,
      idempotency_key: newIdempotencyKey(),
    })
    setShowCreate(true)
  }

  const handleCreateSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    const resolvedCategory =
      form.category === '__custom__' ? form.custom_category.trim() : form.category
    if (!resolvedCategory) {
      setFormError('Category is required.')
      return
    }
    setSaving(true)
    setFormError(null)
    try {
      const res = await expendituresApi.create(orgId, {
        grant_id: form.grant_id,
        project_id: form.project_id,
        transaction_reference: form.transaction_reference.trim(),
        invoice_reference: form.invoice_reference.trim() || null,
        expense_date: form.expense_date,
        category: resolvedCategory,
        amount: form.amount.trim(),
        currency: 'INR',
        description: form.description.trim(),
        status: form.status,
        idempotency_key: form.idempotency_key,
      })
      setShowCreate(false)
      setSuccessMsg(
        res.data.status === 'posted'
          ? `Posted expenditure ${res.data.transaction_reference} (${formatMoney(res.data.amount, res.data.currency)}).`
          : `Saved draft expenditure ${res.data.transaction_reference} (excluded from recognized spend until posted).`
      )
      await loadLedger(1)
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      const details = (
        err as { response?: { data?: { error?: { details?: Array<{ message: string }> } } } }
      )?.response?.data?.error?.details
      setFormError(details?.[0]?.message || apiErr || 'Unable to record expenditure.')
    } finally {
      setSaving(false)
    }
  }

  const columns: Array<TableColumn<ExpenditureDto>> = [
    {
      key: 'ref',
      header: 'Reference & Date',
      render: (e) => (
        <div className="space-y-0.5">
          <Link to={`${basePath}/expenditures/${e.id}`} className="font-semibold text-link hover:underline">
            {e.transaction_reference}
          </Link>
          <p className="text-xs text-text-muted">
            {e.expense_date}
            {e.invoice_reference ? ` · Inv: ${e.invoice_reference}` : ' · No invoice ref'}
            {e.import_batch_id && e.source_row_number ? ` · CSV row #${e.source_row_number}` : ''}
          </p>
        </div>
      ),
    },
    {
      key: 'scope',
      header: 'Grant / Project & Category',
      render: (e) => (
        <div className="space-y-0.5">
          <p className="text-xs font-medium text-text-primary">{e.grant_name || e.grant_id}</p>
          <p className="text-xs text-text-secondary">
            {e.project_name || e.project_id} · <Badge label={e.category} variant="default" />
          </p>
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (e) => (
        <div className="space-y-1">
          <Badge label={e.status.toUpperCase()} variant={expenditureStatusBadgeVariant(e.status)} />
          {e.supersedes_expenditure_id && (
            <p className="text-[11px] text-text-muted">Replacement entry</p>
          )}
          {e.replaced_by_expenditure_id && (
            <p className="text-[11px] text-warning">Replaced by correction</p>
          )}
        </div>
      ),
    },
    {
      key: 'amount',
      header: 'Amount',
      align: 'right',
      render: (e) => (
        <span
          className={`font-semibold font-tabular ${
            e.status === 'posted' ? 'text-text-primary' : 'text-text-muted line-through'
          }`}
        >
          {formatMoney(e.amount, e.currency)}
        </span>
      ),
    },
    {
      key: 'evidence',
      header: 'Evidence',
      render: (e) => (
        <span className="text-xs text-text-secondary">{e.evidence_count} linked file(s)</span>
      ),
    },
    {
      key: 'actions',
      header: 'Actions',
      align: 'right',
      render: (e) => (
        <Link
          to={`${basePath}/expenditures/${e.id}`}
          className="inline-flex items-center px-2.5 py-1.5 text-xs font-medium text-link hover:underline"
        >
          {e.status === 'draft' && canWrite
            ? 'Edit / Post →'
            : e.status === 'posted' && canWrite
              ? 'Inspect / Correct →'
              : 'Details →'}
        </Link>
      ),
    },
  ]

  return (
    <div className="page-layout space-y-6">
      <PageHeader className="flex flex-wrap items-start justify-between gap-4 border-b border-border-default pb-4">
        <div>
          <h1 className="text-h1 font-semibold text-text-primary">Expenditure Ledger</h1>
          <p className="text-sm text-text-secondary mt-1">
            Only current <strong>posted</strong> expenditures contribute to recognized spend. Drafts,
            superseded originals, and void entries remain auditable but are excluded from totals.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Button variant="secondary" onClick={() => void handleExportCsv()}>
            Export CSV
          </Button>
          {canWrite && (
            <>
              <Link to={`/dashboard/${orgId}/imports`}>
                <Button variant="secondary">Bulk CSV Import</Button>
              </Link>
              <Button variant="secondary" onClick={() => openCreateModal('draft')}>
                + New Draft Expenditure
              </Button>
              <Button variant="primary" onClick={() => openCreateModal('posted')}>
                + Record &amp; Post Expenditure
              </Button>
            </>
          )}
        </div>
      </PageHeader>

      {successMsg && (
        <Alert variant="success" message={successMsg} onDismiss={() => setSuccessMsg(null)} />
      )}
      {error && <ErrorPanel message={error} />}

      {summary && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <FinancialMetricTile
            label="Recognized Expenditure (Filtered)"
            amount={summary.recognized_expenditure}
            subtitle={`${summary.posted_count} eligible posted record(s)`}
            emphasis="primary"
          />
          <FinancialMetricTile
            label="Draft Entries (Excluded)"
            countValue={summary.draft_count}
            subtitle="Editable until posted or voided"
            emphasis="info"
          />
          <FinancialMetricTile
            label="Superseded Originals (Excluded)"
            countValue={summary.superseded_count}
            subtitle="Retained for immutable audit history"
            emphasis="warning"
          />
          <FinancialMetricTile
            label="Voided Drafts (Excluded)"
            countValue={summary.void_count}
            subtitle="Cancelled prior to posting"
          />
        </div>
      )}

      <Card title="Search & Filter Ledger">
        <form
          onSubmit={(e) => {
            e.preventDefault()
            void loadLedger(1)
          }}
          className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 items-end"
        >
          <Input
            id="exp-search"
            label="Transaction / Invoice Ref or Notes"
            placeholder="e.g. TXN-2026 or INV-2026"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
          <Select
            id="exp-grant-filter"
            label="Grant"
            value={grantFilter}
            onChange={(e) => setGrantFilter(e.target.value)}
          >
            <option value="">All grants</option>
            {grants.map((g) => (
              <option key={g.id} value={g.id}>
                {g.grant_name}
              </option>
            ))}
          </Select>
          <Select
            id="exp-project-filter"
            label="Project"
            value={projectFilter}
            onChange={(e) => setProjectFilter(e.target.value)}
          >
            <option value="">All projects</option>
            {projects.map((p) => (
              <option key={p.id} value={p.id}>
                {p.name}
              </option>
            ))}
          </Select>
          <Select
            id="exp-status-filter"
            label="Status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
          >
            <option value="">All statuses</option>
            <option value="posted">Posted (Recognized)</option>
            <option value="draft">Draft</option>
            <option value="superseded">Superseded</option>
            <option value="void">Void</option>
          </Select>
          <Select
            id="exp-category-filter"
            label="Category"
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
          >
            <option value="">All categories</option>
            {CATEGORIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </Select>
          <Input
            id="exp-fy-filter"
            label="Financial Year"
            placeholder="e.g. FY 2025-26"
            value={fyFilter}
            onChange={(e) => setFyFilter(e.target.value)}
          />
          <Select
            id="exp-payment-filter"
            label="Payment Method"
            value={paymentMethodFilter}
            onChange={(e) => setPaymentMethodFilter(e.target.value)}
          >
            <option value="">All methods</option>
            <option value="NEFT">NEFT</option>
            <option value="RTGS">RTGS</option>
            <option value="UPI">UPI</option>
            <option value="PFMS_DBT">PFMS DBT</option>
            <option value="Cheque">Cheque</option>
            <option value="Bank Transfer">Bank Transfer</option>
          </Select>
          <Select
            id="exp-sort-by"
            label="Sort Order"
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value as typeof sortBy)}
          >
            <option value="expense_date_desc">Newest First</option>
            <option value="expense_date_asc">Oldest First</option>
            <option value="amount_desc">Highest Amount</option>
            <option value="amount_asc">Lowest Amount</option>
          </Select>
          <Input
            id="exp-start-date"
            label="Expense Date From"
            type="date"
            value={startDate}
            onChange={(e) => setStartDate(e.target.value)}
          />
          <Input
            id="exp-end-date"
            label="Expense Date To"
            type="date"
            value={endDate}
            onChange={(e) => setEndDate(e.target.value)}
          />
          <div className="flex gap-2">
            <Button type="submit" variant="secondary">
              Apply Filters
            </Button>
            {(search || grantFilter || projectFilter || categoryFilter || statusFilter || startDate || endDate) && (
              <Button
                variant="tertiary"
                onClick={() => {
                  setSearch('')
                  setGrantFilter('')
                  setProjectFilter('')
                  setCategoryFilter('')
                  setStatusFilter('')
                  setStartDate('')
                  setEndDate('')
                }}
              >
                Reset
              </Button>
            )}
          </div>
        </form>
      </Card>

      {loading ? (
        <LoadingSkeleton className="h-64 w-full" />
      ) : error && items.length === 0 ? null : items.length === 0 ? (
        <Card>
          <EmptyState
            title="No Expenditure Records Found"
            description="Record draft or posted expenditures linked to a grant and project."
          />
        </Card>
      ) : (
        <div className="space-y-4">
          <DataTable
            caption="Organization Expenditure Ledger"
            unitLabel="INR (₹)"
            columns={columns}
            rows={items}
            keyExtractor={(e) => e.id}
            emptyMessage="No expenditure entries match the current filters."
          />
          <Pagination
            page={meta.page}
            pageSize={meta.page_size}
            total={meta.total}
            totalPages={meta.total_pages}
            onPageChange={(p) => void loadLedger(p)}
          />
        </div>
      )}

      {/* Create Expenditure Modal (Draft or Direct Post) */}
      <Modal
        isOpen={showCreate}
        onClose={() => {
          if (!saving) setShowCreate(false)
        }}
        title={form.status === 'posted' ? 'Record & Post Expenditure' : 'Create Draft Expenditure'}
        description={
          form.status === 'posted'
            ? 'Posted entries update recognized expenditure balances immediately and cannot be edited in place afterward.'
            : 'Draft entries can be edited and evidence-linked before posting.'
        }
        maxWidthClass="max-w-2xl"
      >
        <form onSubmit={handleCreateSubmit} className="space-y-4">
          {formError && <Alert variant="danger" message={formError} />}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Select
              id="create-exp-grant"
              label="Grant"
              required
              value={form.grant_id}
              onChange={(e) => setForm({ ...form, grant_id: e.target.value })}
            >
              {grants.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.grant_name}
                </option>
              ))}
            </Select>
            <Select
              id="create-exp-project"
              label="Project"
              required
              value={form.project_id}
              onChange={(e) => setForm({ ...form, project_id: e.target.value })}
            >
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </Select>
            <Input
              id="create-exp-txn"
              label="Transaction Reference"
              required
              placeholder="e.g. TXN-2026-010"
              value={form.transaction_reference}
              onChange={(e) => setForm({ ...form, transaction_reference: e.target.value })}
            />
            <Input
              id="create-exp-inv"
              label="Invoice Reference (optional)"
              placeholder="e.g. INV-2026-101"
              value={form.invoice_reference}
              onChange={(e) => setForm({ ...form, invoice_reference: e.target.value })}
            />
            <Input
              id="create-exp-date"
              label="Expense Date"
              type="date"
              required
              value={form.expense_date}
              onChange={(e) => setForm({ ...form, expense_date: e.target.value })}
            />
            <Input
              id="create-exp-amount"
              label="Amount (INR)"
              required
              currencyPrefix
              placeholder="e.g. 50000.00"
              value={form.amount}
              onChange={(e) => setForm({ ...form, amount: e.target.value })}
            />
            <Select
              id="create-exp-cat"
              label="Category"
              value={form.category}
              onChange={(e) => setForm({ ...form, category: e.target.value })}
            >
              {CATEGORIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
              <option value="__custom__">Other (specify)</option>
            </Select>
            <Select
              id="create-exp-status"
              label="Initial State"
              value={form.status}
              onChange={(e) => setForm({ ...form, status: e.target.value as 'draft' | 'posted' })}
            >
              <option value="draft">Save as Draft</option>
              <option value="posted">Post Immediately</option>
            </Select>
            {form.category === '__custom__' && (
              <div className="md:col-span-2">
                <Input
                  id="create-exp-custom-cat"
                  label="Custom Category"
                  required
                  value={form.custom_category}
                  onChange={(e) => setForm({ ...form, custom_category: e.target.value })}
                />
              </div>
            )}
            <div className="md:col-span-2">
              <Textarea
                id="create-exp-desc"
                label="Description"
                required
                placeholder="Describe goods/services procured, milestone, or purpose..."
                value={form.description}
                onChange={(e) => setForm({ ...form, description: e.target.value })}
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" disabled={saving} onClick={() => setShowCreate(false)}>
              Cancel
            </Button>
            <Button
              type="submit"
              variant="primary"
              isLoading={saving}
              loadingText="Saving..."
              disabled={!form.grant_id || !form.project_id}
            >
              {form.status === 'posted' ? 'Post Expenditure' : 'Save Draft'}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
