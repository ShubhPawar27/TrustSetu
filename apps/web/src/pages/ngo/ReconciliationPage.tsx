import { PageHeader } from '@/components/PageHeader'
import { useEffect, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import {
  grantsApi,
  reconciliationApi,
  type FindingDto,
  type GrantDetailDto,
  type GrantDto,
  type GrantReconciliationSummaryDto,
  type ReconciliationRunDto,
  type ReportedBalanceDto,
} from '@/lib/api'
import { useAuth } from '@/features/auth/AuthContext'
import { canManageNgoFinance, formatINR } from '@/lib/permissions'
import { Alert } from '@/components/Alert'
import { Badge } from '@/components/Badge'
import { Button } from '@/components/Button'
import { Card } from '@/components/Card'
import { DataTable, type TableColumn } from '@/components/DataTable'
import { EmptyState } from '@/components/EmptyState'
import { ErrorPanel } from '@/components/ErrorPanel'
import { FinancialMetricTile } from '@/components/FinancialMetricTile'
import { Input, Select } from '@/components/FormField'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import { Modal } from '@/components/Modal'
import { Pagination } from '@/components/Pagination'
import { ReviewCaseStatusBadge } from '@/components/ReviewCaseBadge'

const RULE_CODE_OPTIONS = [
  { value: '', label: 'All Rules (RULE-01 – RULE-06)' },
  { value: 'RULE-01', label: 'RULE-01 · Duplicate Invoice Reference' },
  { value: 'RULE-02', label: 'RULE-02 · Budget Category Overspend' },
  { value: 'RULE-03', label: 'RULE-03 · Out-of-Period Expenditure' },
  { value: 'RULE-04', label: 'RULE-04 · Missing Required Evidence' },
  { value: 'RULE-05', label: 'RULE-05 · Balance Mismatch' },
  { value: 'RULE-06', label: 'RULE-06 · Invalid Transaction (Ingestion)' },
]

function runStatusVariant(
  status: string
): 'default' | 'success' | 'warning' | 'danger' | 'info' {
  switch (status) {
    case 'completed':
      return 'success'
    case 'running':
      return 'info'
    case 'failed':
      return 'danger'
    default:
      return 'default'
  }
}

export function ReconciliationPage() {
  const { organizationId, grantId } = useParams<{
    organizationId: string
    grantId: string
  }>()
  const location = useLocation()
  const { user } = useAuth()
  const orgId = organizationId || user?.organization_memberships?.[0]?.organization_id || ''
  const isReviewerRoute = location.pathname.startsWith('/review')
  const basePath = isReviewerRoute ? `/review/organizations/${orgId}` : `/dashboard/${orgId}`
  const canEdit = !isReviewerRoute && canManageNgoFinance(user, orgId)

  const [grant, setGrant] = useState<GrantDetailDto | null>(null)
  const [runs, setRuns] = useState<ReconciliationRunDto[]>([])
  const [runsMeta, setRunsMeta] = useState({ page: 1, page_size: 10, total: 0, total_pages: 0 })
  const [selectedRun, setSelectedRun] = useState<ReconciliationRunDto | null>(null)
  const [currentFingerprint, setCurrentFingerprint] = useState<string | null>(null)

  const [findings, setFindings] = useState<FindingDto[]>([])
  const [findingsMeta, setFindingsMeta] = useState({
    page: 1,
    page_size: 20,
    total: 0,
    total_pages: 0,
  })
  const [ruleCodeFilter, setRuleCodeFilter] = useState('')

  const [reportedBalances, setReportedBalances] = useState<ReportedBalanceDto[]>([])
  const [showAddReportedBalance, setShowAddReportedBalance] = useState(false)
  const [savingRb, setSavingRb] = useState(false)
  const [rbError, setRbError] = useState<string | null>(null)
  const [rbForm, setRbForm] = useState({
    balance_type: 'remaining_award' as ReportedBalanceDto['balance_type'],
    reported_amount: '',
    reporting_period_start: '',
    reporting_period_end: '',
    source_description: '',
  })

  // Evaluation configuration inputs
  const [periodStart, setPeriodStart] = useState('')
  const [periodEnd, setPeriodEnd] = useState('')
  const [evidenceThreshold, setEvidenceThreshold] = useState('')

  const [orgGrants, setOrgGrants] = useState<GrantDto[]>([])
  const [orgReconSummaries, setOrgReconSummaries] = useState<Record<string, GrantReconciliationSummaryDto>>({})

  const [loading, setLoading] = useState(true)
  const [runningEval, setRunningEval] = useState(false)
  const [loadingFindings, setLoadingFindings] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  useEffect(() => {
    if (!orgId) {
      setError('Missing organization identifier.')
      setLoading(false)
      return
    }
    if (!grantId) {
      loadOrgDirectory()
      return
    }
    loadInitial()
  }, [orgId, grantId, runsMeta.page])

  async function loadOrgDirectory() {
    if (!orgId) return
    setLoading(true)
    setError(null)
    try {
      const [gRes, sRes] = await Promise.all([
        grantsApi.list(orgId, { page: 1, page_size: 100 }),
        reconciliationApi.getOrgSummary(orgId),
      ])
      setOrgGrants(gRes.data)
      const map: Record<string, GrantReconciliationSummaryDto> = {}
      for (const s of sRes.data) {
        map[s.grant_id] = s
      }
      setOrgReconSummaries(map)
    } catch (err: any) {
      setError(err?.response?.data?.error?.message || 'Failed to load grants reconciliation summary.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    if (!orgId || !selectedRun) {
      setFindings([])
      return
    }
    loadFindings(selectedRun.id, findingsMeta.page, ruleCodeFilter)
  }, [orgId, selectedRun?.id, findingsMeta.page, ruleCodeFilter])

  async function loadInitial() {
    if (!orgId || !grantId) return
    setLoading(true)
    setError(null)
    try {
      const [grantRes, runsRes, rbRes] = await Promise.all([
        grantsApi.get(orgId, grantId),
        reconciliationApi.listForGrant(orgId, grantId, { page: runsMeta.page, page_size: 10 }),
        reconciliationApi.listReportedBalances(orgId, grantId, { page: 1, page_size: 20 }),
      ])
      setGrant(grantRes.data)
      setRuns(runsRes.data)
      if (runsRes.meta) setRunsMeta(runsRes.meta)
      setCurrentFingerprint(runsRes.current_input_fingerprint ?? null)
      setReportedBalances(rbRes.data)

      if (runsRes.data.length > 0 && !selectedRun) {
        setSelectedRun(runsRes.data[0])
      } else if (runsRes.data.length > 0 && selectedRun) {
        const refreshed = runsRes.data.find((r) => r.id === selectedRun.id) ?? runsRes.data[0]
        setSelectedRun(refreshed)
      }
    } catch (err: any) {
      setError(err?.response?.data?.error?.message || 'Failed to load reconciliation workspace.')
    } finally {
      setLoading(false)
    }
  }

  async function loadFindings(runId: string, page: number, ruleCode: string) {
    if (!orgId) return
    setLoadingFindings(true)
    try {
      const res = await reconciliationApi.listFindings(orgId, runId, {
        rule_code: ruleCode || undefined,
        page,
        page_size: 20,
      })
      setFindings(res.data)
      if (res.meta) setFindingsMeta(res.meta)
    } catch (err: any) {
      setError(err?.response?.data?.error?.message || 'Failed to load reconciliation findings.')
    } finally {
      setLoadingFindings(false)
    }
  }

  async function handleRunReconciliation(e?: React.FormEvent) {
    if (e) e.preventDefault()
    if (!orgId || !grantId) return
    if (periodStart && periodEnd && periodEnd < periodStart) {
      setError('Reporting period end date cannot be earlier than start date.')
      return
    }
    setRunningEval(true)
    setError(null)
    setSuccessMsg(null)
    try {
      const res = await reconciliationApi.initiate(orgId, grantId, {
        reporting_period_start: periodStart || null,
        reporting_period_end: periodEnd || null,
        evidence_required_above_amount: evidenceThreshold.trim() || null,
      })
      const run = res.data
      setSelectedRun(run)
      setFindingsMeta((prev) => ({ ...prev, page: 1 }))
      setSuccessMsg(
        run.reused
          ? `Equivalent completed evaluation reused (${run.finding_count} finding(s)).`
          : `GrantTrace reconciliation completed (${run.finding_count} finding(s)).`
      )
      await loadInitial()
      await loadFindings(run.id, 1, ruleCodeFilter)
    } catch (err: any) {
      const detail = err?.response?.data?.error?.details?.[0]?.message
      setError(detail || err?.response?.data?.error?.message || 'Reconciliation execution failed.')
    } finally {
      setRunningEval(false)
    }
  }

  async function handleCreateReportedBalance(e: React.FormEvent) {
    e.preventDefault()
    if (!orgId || !grantId) return
    setSavingRb(true)
    setRbError(null)
    try {
      await reconciliationApi.createReportedBalance(orgId, grantId, {
        balance_type: rbForm.balance_type,
        reported_amount: rbForm.reported_amount.trim(),
        reporting_period_start: rbForm.reporting_period_start || null,
        reporting_period_end: rbForm.reporting_period_end || null,
        source_description: rbForm.source_description.trim() || null,
      })
      setShowAddReportedBalance(false)
      setRbForm({
        balance_type: 'remaining_award',
        reported_amount: '',
        reporting_period_start: '',
        reporting_period_end: '',
        source_description: '',
      })
      setSuccessMsg(
        'Reported balance recorded. Previous reconciliation runs may now be stale — re-run GrantTrace to evaluate RULE-05.'
      )
      await loadInitial()
    } catch (err: any) {
      const detail = err?.response?.data?.error?.details?.[0]?.message
      setRbError(detail || err?.response?.data?.error?.message || 'Failed to save reported balance.')
    } finally {
      setSavingRb(false)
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

  if (!grantId) {
    return (
      <div className="page-layout space-y-6">
        <PageHeader className="border-b border-border-default pb-4">
          <div className="flex flex-wrap items-center gap-3">
            <h1 className="text-h1 font-semibold text-text-primary">
              GrantTrace Deterministic Reconciliation
            </h1>
            <Badge label="Deterministic Rules" variant="info" />
          </div>
          <p className="text-sm text-text-secondary mt-1">
            Select a grant below to inspect evaluation runs, review candidates, or execute GrantTrace checks.
          </p>
        </PageHeader>

        <Alert
          variant="info"
          message="GrantTrace evaluates posted expenditures, budget allocations, grant periods, evidence links, and reported balances without altering ledger records. Findings are review candidates and do not establish fraud or misconduct."
        />

        <Card title="Grants &amp; Latest Evaluation Status">
          <DataTable
            caption="Grant Reconciliation Overview"
            columns={[
              {
                key: 'grant_name',
                header: 'Grant',
                render: (g) => (
                  <div>
                    <Link
                      to={`${basePath}/grants/${g.id}/reconciliations`}
                      className="font-medium text-link hover:underline"
                    >
                      {g.grant_name}
                    </Link>
                    <p className="text-xs text-text-muted">{g.funding_source}</p>
                  </div>
                ),
              },
              {
                key: 'status',
                header: 'Latest Evaluation',
                render: (g) => {
                  const s = orgReconSummaries[g.id]
                  if (!s || !s.latest_run_id) {
                    return <Badge label="NOT RUN" variant="default" />
                  }
                  return (
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Badge
                        label={(s.latest_run_status || 'unknown').toUpperCase()}
                        variant={runStatusVariant(s.latest_run_status || '')}
                      />
                      {s.is_stale && <Badge label="STALE" variant="warning" />}
                    </div>
                  )
                },
              },
              {
                key: 'findings',
                header: 'Findings',
                align: 'right',
                render: (g) => {
                  const s = orgReconSummaries[g.id]
                  return (
                    <span className="font-semibold">
                      {s?.latest_run_id ? s.finding_count : '—'}
                    </span>
                  )
                },
              },
              {
                key: 'actions',
                header: 'Workspace',
                align: 'right',
                render: (g) => (
                  <Link
                    to={`${basePath}/grants/${g.id}/reconciliations`}
                    className="text-xs font-medium text-link hover:underline whitespace-nowrap"
                  >
                    Open GrantTrace →
                  </Link>
                ),
              },
            ]}
            rows={orgGrants}
            keyExtractor={(g) => g.id}
            emptyMessage="No grants recorded for this organization yet."
          />
        </Card>
      </div>
    )
  }

  if (!grant) return null
  const fs = grant.financial_summary

  const findingColumns: Array<TableColumn<FindingDto>> = [
    {
      key: 'rule_code',
      header: 'Rule',
      render: (f) => (
        <div className="space-y-0.5">
          <Badge label={f.rule_code} variant="warning" />
          <p className="text-[11px] text-text-muted">v{f.rule_version}</p>
        </div>
      ),
    },
    {
      key: 'summary',
      header: 'Review Candidate Summary',
      render: (f) => (
        <div className="max-w-xl">
          <Link
            to={`${basePath}/reconciliations/${f.rule_run_id}/findings/${f.id}`}
            className="font-medium text-link hover:underline"
          >
            {f.summary}
          </Link>
          <p className="text-xs text-text-muted mt-0.5">
            {f.finding_records_count} supporting record(s) · Fingerprint:{' '}
            <code className="text-[11px]">{f.finding_fingerprint.slice(0, 12)}…</code>
          </p>
        </div>
      ),
    },
    {
      key: 'observed_amount',
      header: 'Observed (INR)',
      align: 'right',
      render: (f) => (
        <span className="whitespace-nowrap">
          {f.observed_amount != null ? formatINR(f.observed_amount) : 'N/A'}
        </span>
      ),
    },
    {
      key: 'expected_amount',
      header: 'Expected (INR)',
      align: 'right',
      render: (f) => (
        <span className="whitespace-nowrap">
          {f.expected_amount != null ? formatINR(f.expected_amount) : 'N/A'}
        </span>
      ),
    },
    {
      key: 'difference_amount',
      header: 'Difference (INR)',
      align: 'right',
      render: (f) => (
        <span className="font-semibold whitespace-nowrap">
          {f.difference_amount != null ? formatINR(f.difference_amount) : 'N/A'}
        </span>
      ),
    },
    {
      key: 'actions',
      header: 'Inspect',
      align: 'right',
      render: (f) => (
        <div className="flex flex-col items-end gap-1">
          <Link
            to={`${basePath}/reconciliations/${f.rule_run_id}/findings/${f.id}`}
            className="text-xs font-medium text-link hover:underline whitespace-nowrap"
          >
            View Breakdown →
          </Link>
          {f.review_case_id && f.review_case_status && (
            <Link
              to={
                isReviewerRoute
                  ? `/review/cases/${f.review_case_id}`
                  : `/dashboard/${orgId}/clarifications/${f.review_case_id}`
              }
              className="inline-flex items-center gap-1 hover:opacity-80"
            >
              <ReviewCaseStatusBadge status={f.review_case_status} />
            </Link>
          )}
        </div>
      ),
    },
  ]

  const runColumns: Array<TableColumn<ReconciliationRunDto>> = [
    {
      key: 'started_at',
      header: 'Evaluated At',
      render: (r) => (
        <div className="space-y-0.5">
          <span className="font-medium text-text-primary whitespace-nowrap">
            {new Date(r.started_at).toLocaleString('en-IN')}
          </span>
          <p className="text-[11px] text-text-muted">Ruleset v{r.ruleset_version}</p>
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (r) => (
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge label={r.status.toUpperCase()} variant={runStatusVariant(r.status)} />
          {r.is_stale && <Badge label="STALE" variant="warning" />}
        </div>
      ),
    },
    {
      key: 'fingerprint',
      header: 'Input Fingerprint',
      render: (r) => (
        <code className="text-xs text-text-secondary" title={r.input_fingerprint}>
          {r.input_fingerprint.slice(0, 16)}…
        </code>
      ),
    },
    {
      key: 'finding_count',
      header: 'Findings',
      align: 'right',
      render: (r) => <span className="font-semibold">{r.finding_count}</span>,
    },
    {
      key: 'select',
      header: 'Action',
      align: 'right',
      render: (r) => (
        <Button
          size="sm"
          variant={selectedRun?.id === r.id ? 'primary' : 'secondary'}
          onClick={() => {
            setSelectedRun(r)
            setFindingsMeta((prev) => ({ ...prev, page: 1 }))
          }}
        >
          {selectedRun?.id === r.id ? 'Selected' : 'Inspect Run'}
        </Button>
      ),
    },
  ]

  const isLatestStale =
    runs.length > 0 &&
    runs[0].status === 'completed' &&
    (runs[0].is_stale ||
      (currentFingerprint != null && runs[0].input_fingerprint !== currentFingerprint))

  return (
    <div className="page-layout space-y-6">
      {/* Header */}
      <PageHeader className="flex flex-wrap items-start justify-between gap-4 border-b border-border-default pb-4">
        <div>
          <Link
            to={`${basePath}/grants/${grant.id}`}
            className="text-xs font-medium text-link hover:underline"
          >
            ← Back to {grant.grant_name}
          </Link>
          <div className="flex flex-wrap items-center gap-3 mt-1">
            <h1 className="text-h1 font-semibold text-text-primary">
              GrantTrace Reconciliation
            </h1>
            <Badge label="Deterministic Rules" variant="info" />
            {isLatestStale && <Badge label="Stale Evaluation" variant="warning" />}
          </div>
          <p className="text-sm text-text-secondary mt-1">
            Grant: <strong className="text-text-primary">{grant.grant_name}</strong> ·{' '}
            {grant.start_date} to {grant.end_date ?? 'Ongoing'}
          </p>
        </div>
        {canEdit && (
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" onClick={() => setShowAddReportedBalance(true)}>
              + Record Reported Balance (RULE-05)
            </Button>
            <Button
              variant="primary"
              isLoading={runningEval}
              loadingText="Evaluating..."
              onClick={() => handleRunReconciliation()}
            >
              Run GrantTrace Reconciliation
            </Button>
          </div>
        )}
      </PageHeader>

      <Alert
        variant="info"
        message="GrantTrace executes deterministic, versioned accounting checks on posted records without altering ledger entries. Findings are review candidates and do not establish fraud or misconduct."
      />

      {isLatestStale && (
        <Alert
          variant="warning"
          message="Financial records, evidence links, or reported balances have changed since the latest completed reconciliation run. Re-run GrantTrace to evaluate the current snapshot."
        />
      )}

      {successMsg && (
        <Alert variant="success" message={successMsg} onDismiss={() => setSuccessMsg(null)} />
      )}
      {error && <ErrorPanel message={error} />}

      {/* Grant Financial Summary Tiles */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        <FinancialMetricTile
          label="Awarded Grant Amount"
          amount={fs.award_amount}
          subtitle="Sanctioned ceiling (INR)"
          emphasis="default"
        />
        <FinancialMetricTile
          label="Actual Funds Received"
          amount={fs.funds_received}
          subtitle={`Undisbursed award: ${formatINR(fs.undisbursed_award)}`}
          emphasis="primary"
        />
        <FinancialMetricTile
          label="Recognized Expenditure"
          amount={fs.recognized_expenditure}
          subtitle={`${fs.posted_expenditure_count ?? 0} posted entry(ies)`}
          emphasis="primary"
        />
        <FinancialMetricTile
          label="Remaining Award"
          amount={fs.remaining_award}
          subtitle="Awarded minus recognized expenditure"
          emphasis="info"
        />
        <FinancialMetricTile
          label="Remaining Received Funds"
          amount={fs.remaining_received_funds}
          subtitle="Actual funds received minus recognized spend"
          emphasis="warning"
        />
        <FinancialMetricTile
          label="Current Budget Allocated"
          amount={fs.total_allocated}
          subtitle={`Unallocated award: ${formatINR(fs.unallocated_award)}`}
        />
      </div>

      {/* Evaluation Parameters (for NGO Admin / Finance) */}
      {canEdit && (
        <Card
          title="Evaluation Scope &amp; Rule Configuration"
          subtitle="Optionally override the evaluation period or configure an explicit RULE-04 evidence threshold (INR)"
        >
          <form
            onSubmit={handleRunReconciliation}
            className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4 items-end"
          >
            <Input
              id="recon-period-start"
              label="Period Start (Optional)"
              type="date"
              value={periodStart}
              onChange={(e) => setPeriodStart(e.target.value)}
            />
            <Input
              id="recon-period-end"
              label="Period End (Optional)"
              type="date"
              value={periodEnd}
              onChange={(e) => setPeriodEnd(e.target.value)}
            />
            <Input
              id="recon-evidence-threshold"
              label="RULE-04 Evidence Above (INR)"
              placeholder="Leave blank if unconfigured"
              value={evidenceThreshold}
              onChange={(e) => setEvidenceThreshold(e.target.value)}
            />
            <Button
              type="submit"
              variant="primary"
              isLoading={runningEval}
              loadingText="Running..."
            >
              Run Evaluation
            </Button>
          </form>
        </Card>
      )}

      {/* Selected Run Summary & Findings */}
      <Card
        title="Reconciliation Findings"
        subtitle={
          selectedRun
            ? `Evaluated ${new Date(selectedRun.started_at).toLocaleString('en-IN')} · Ruleset v${selectedRun.ruleset_version} · Status: ${selectedRun.status.toUpperCase()}`
            : 'No reconciliation runs recorded yet for this grant'
        }
      >
        {!selectedRun ? (
          <EmptyState
            title="No reconciliation runs yet"
            description={
              canEdit
                ? 'Click "Run GrantTrace Reconciliation" to evaluate posted expenditures, allocations, dates, and reported balances.'
                : 'No completed or in-progress GrantTrace evaluations exist for this grant yet.'
            }
          />
        ) : (
          <div className="space-y-4">
            {/* Run metadata strip */}
            <div className="bg-surface-subtle/60 border border-border-default rounded-lg p-3 flex flex-wrap items-center justify-between gap-3 text-xs">
              <div className="flex flex-wrap items-center gap-3">
                <Badge
                  label={selectedRun.status.toUpperCase()}
                  variant={runStatusVariant(selectedRun.status)}
                />
                {selectedRun.is_stale && <Badge label="STALE SNAPSHOT" variant="warning" />}
                <span className="text-text-secondary">
                  Fingerprint: <code>{selectedRun.input_fingerprint.slice(0, 20)}…</code>
                </span>
                <span className="text-text-secondary">
                  Completed:{' '}
                  {selectedRun.completed_at
                    ? new Date(selectedRun.completed_at).toLocaleString('en-IN')
                    : 'In progress / Failed'}
                </span>
              </div>
              {selectedRun.status === 'failed' && canEdit && (
                <Button
                  size="sm"
                  variant="secondary"
                  isLoading={runningEval}
                  onClick={() => handleRunReconciliation()}
                >
                  Retry Evaluation
                </Button>
              )}
            </div>

            {selectedRun.status === 'failed' && (
              <Alert
                variant="danger"
                message="This reconciliation run ended with status FAILED. No partial findings were persisted and all financial ledger records remain intact."
              />
            )}

            {/* Rule filter */}
            <div className="flex flex-wrap items-end justify-between gap-3">
              <div className="w-full sm:w-80">
                <Select
                  id="findings-rule-filter"
                  label="Filter by Rule Code"
                  value={ruleCodeFilter}
                  onChange={(e) => {
                    setRuleCodeFilter(e.target.value)
                    setFindingsMeta((prev) => ({ ...prev, page: 1 }))
                  }}
                >
                  {RULE_CODE_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </Select>
              </div>
              <p className="text-xs text-text-muted">
                Showing {findings.length} of {findingsMeta.total} finding(s)
              </p>
            </div>

            {loadingFindings ? (
              <LoadingSkeleton className="h-40" />
            ) : (
              <>
                <DataTable
                  caption="GrantTrace Findings"
                  unitLabel="INR (₹)"
                  periodLabel={`${grant.start_date} – ${grant.end_date ?? 'Ongoing'}`}
                  columns={findingColumns}
                  rows={findings}
                  keyExtractor={(f) => f.id}
                  emptyMessage={
                    selectedRun.status === 'completed'
                      ? 'No rule findings detected for this filter in the selected evaluation.'
                      : 'No findings available for this run.'
                  }
                />
                <Pagination
                  page={findingsMeta.page}
                  pageSize={findingsMeta.page_size}
                  total={findingsMeta.total}
                  totalPages={findingsMeta.total_pages}
                  onPageChange={(nextPage) =>
                    setFindingsMeta((prev) => ({ ...prev, page: nextPage }))
                  }
                />
              </>
            )}
          </div>
        )}
      </Card>

      {/* Reported Balances (RULE-05 Inputs) */}
      <Card
        title="Submitted Reported Balances (RULE-05)"
        subtitle="NGO-reported balances compared against deterministically calculated grant metrics"
      >
        <DataTable
          caption="Reported Balances"
          unitLabel="INR (₹)"
          columns={[
            {
              key: 'balance_type',
              header: 'Balance Metric',
              render: (rb) => (
                <span className="font-medium text-text-primary">
                  {rb.balance_type.replace(/_/g, ' ')}
                </span>
              ),
            },
            {
              key: 'reported_amount',
              header: 'Reported Amount (INR)',
              align: 'right',
              render: (rb) => <span className="font-semibold">{formatINR(rb.reported_amount)}</span>,
            },
            {
              key: 'period',
              header: 'Period',
              render: (rb) => (
                <span className="text-xs text-text-secondary">
                  {rb.reporting_period_start || rb.reporting_period_end
                    ? `${rb.reporting_period_start ?? '…'} – ${rb.reporting_period_end ?? '…'}`
                    : 'Grant-wide'}
                </span>
              ),
            },
            {
              key: 'source_description',
              header: 'Source Note',
              render: (rb) => (
                <span className="text-xs text-text-secondary">{rb.source_description || '—'}</span>
              ),
            },
            {
              key: 'created_at',
              header: 'Recorded At',
              render: (rb) => (
                <span className="text-xs text-text-muted">
                  {new Date(rb.created_at).toLocaleString('en-IN')}
                </span>
              ),
            },
          ]}
          rows={reportedBalances}
          keyExtractor={(rb) => rb.id}
          emptyMessage="No reported balances submitted for this grant. RULE-05 skips evaluation until an external/NGO reported balance is recorded."
        />
      </Card>

      {/* Reconciliation Run History */}
      <Card title="Evaluation Run History" subtitle="Reproducible run log with ruleset versions and input fingerprints">
        <DataTable
          caption="Reconciliation Runs"
          columns={runColumns}
          rows={runs}
          keyExtractor={(r) => r.id}
          emptyMessage="No reconciliation runs recorded yet."
        />
        <Pagination
          page={runsMeta.page}
          pageSize={runsMeta.page_size}
          total={runsMeta.total}
          totalPages={runsMeta.total_pages}
          onPageChange={(nextPage) => setRunsMeta((prev) => ({ ...prev, page: nextPage }))}
        />
      </Card>

      {/* Modal: Record Reported Balance */}
      {canEdit && (
        <Modal
          isOpen={showAddReportedBalance}
          onClose={() => setShowAddReportedBalance(false)}
          title="Record Reported Balance (RULE-05)"
        >
          <form onSubmit={handleCreateReportedBalance} className="space-y-4">
            {rbError && <ErrorPanel message={rbError} />}
            <Select
              id="rb-balance-type"
              label="Balance Metric Type"
              value={rbForm.balance_type}
              onChange={(e) =>
                setRbForm((prev) => ({
                  ...prev,
                  balance_type: e.target.value as ReportedBalanceDto['balance_type'],
                }))
              }
            >
              <option value="remaining_award">Remaining Award</option>
              <option value="remaining_received_funds">Remaining Received Funds</option>
              <option value="recognized_expenditure">Recognized Expenditure</option>
              <option value="funds_received">Funds Received</option>
              <option value="undisbursed_award">Undisbursed Award</option>
            </Select>
            <Input
              id="rb-amount"
              label="Reported Amount (INR)"
              placeholder="e.g. 440000.00"
              required
              value={rbForm.reported_amount}
              onChange={(e) => setRbForm((prev) => ({ ...prev, reported_amount: e.target.value }))}
            />
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <Input
                id="rb-start"
                label="Period Start (Optional)"
                type="date"
                value={rbForm.reporting_period_start}
                onChange={(e) =>
                  setRbForm((prev) => ({ ...prev, reporting_period_start: e.target.value }))
                }
              />
              <Input
                id="rb-end"
                label="Period End (Optional)"
                type="date"
                value={rbForm.reporting_period_end}
                onChange={(e) =>
                  setRbForm((prev) => ({ ...prev, reporting_period_end: e.target.value }))
                }
              />
            </div>
            <Input
              id="rb-source-desc"
              label="Source Description (Optional)"
              placeholder="e.g. Q2 Utilization Certificate submitted to donor"
              value={rbForm.source_description}
              onChange={(e) =>
                setRbForm((prev) => ({ ...prev, source_description: e.target.value }))
              }
            />
            <div className="flex justify-end gap-2 pt-2">
              <Button variant="secondary" onClick={() => setShowAddReportedBalance(false)}>
                Cancel
              </Button>
              <Button type="submit" variant="primary" isLoading={savingRb} loadingText="Saving...">
                Save Reported Balance
              </Button>
            </div>
          </form>
        </Modal>
      )}
    </div>
  )
}
