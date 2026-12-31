import { PageHeader } from '@/components/PageHeader'
import { useEffect, useState } from 'react'
import { Link, Navigate, useParams } from 'react-router-dom'
import {
  integrationsApi,
  organizationsApi,
  reconciliationApi,
  type AuditEventDto,
  type ComplianceReadinessDto,
  type GrantReconciliationSummaryDto,
  type NotificationOutboxDto,
  type OrgFinancialSummaryDto,
} from '@/lib/api'
import { useAuth } from '@/features/auth/AuthContext'
import { canManageNgoFinance, formatINR, getNgoMemberships } from '@/lib/permissions'
import { Badge } from '@/components/Badge'
import { Button } from '@/components/Button'
import { Card } from '@/components/Card'
import { DataTable, type TableColumn } from '@/components/DataTable'
import { EmptyState } from '@/components/EmptyState'
import { ErrorPanel } from '@/components/ErrorPanel'
import { FinancialChart } from '@/components/FinancialChart'
import { FinancialMetricTile } from '@/components/FinancialMetricTile'
import { Input } from '@/components/FormField'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'

type GrantBreakdownRow = OrgFinancialSummaryDto['grant_breakdown'][number]

export function NgoDashboard() {
  const { organizationId } = useParams<{ organizationId: string }>()
  const { user } = useAuth()
  const memberships = getNgoMemberships(user)
  const membership = memberships.find((m) => m.organization_id === organizationId)
  const hasMembership = Boolean(membership)

  const [summary, setSummary] = useState<OrgFinancialSummaryDto | null>(null)
  const [auditEvents, setAuditEvents] = useState<AuditEventDto[]>([])
  const [compliance, setCompliance] = useState<ComplianceReadinessDto | null>(null)
  const [notifications, setNotifications] = useState<NotificationOutboxDto[]>([])
  const [markingNotifId, setMarkingNotifId] = useState<string | null>(null)
  const [reconSummaries, setReconSummaries] = useState<Record<string, GrantReconciliationSummaryDto>>({})
  const [reportingPeriod, setReportingPeriod] = useState('')
  const [appliedPeriod, setAppliedPeriod] = useState('')
  const [startDate, setStartDate] = useState('')
  const [endDate, setEndDate] = useState('')
  const [appliedStartDate, setAppliedStartDate] = useState('')
  const [appliedEndDate, setAppliedEndDate] = useState('')
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    if (!organizationId || !hasMembership) {
      setLoading(false)
      return
    }
    loadDashboard(organizationId, appliedPeriod, appliedStartDate, appliedEndDate)
  }, [organizationId, hasMembership, appliedPeriod, appliedStartDate, appliedEndDate])

  // Redirect /dashboard cleanly to first active org (after all hooks run unconditionally)
  if (!organizationId && memberships.length > 0) {
    return <Navigate to={`/dashboard/${memberships[0].organization_id}`} replace />
  }

  async function loadDashboard(
    orgId: string,
    period: string,
    fromDate: string,
    toDate: string
  ) {
    setLoading(true)
    setError(null)
    try {
      const [sumRes, auditRes, reconRes] = await Promise.all([
        organizationsApi.financialSummary(orgId, {
          reporting_period: period || undefined,
          start_date: fromDate || undefined,
          end_date: toDate || undefined,
        }),
        organizationsApi.listAuditEvents(orgId, { page: 1, page_size: 10 }),
        reconciliationApi
          .getOrgSummary(orgId)
          .catch(() => ({ data: [] as GrantReconciliationSummaryDto[] })),
      ])
      setSummary(sumRes.data)
      setAuditEvents(auditRes.data)
      const rMap: Record<string, GrantReconciliationSummaryDto> = {}
      for (const item of reconRes.data) {
        rMap[item.grant_id] = item
      }
      setReconSummaries(rMap)
      void Promise.all([
        organizationsApi.getComplianceReadiness?.(orgId)?.catch(() => null) ?? Promise.resolve(null),
        integrationsApi.listOrgNotifications?.(orgId, { page: 1, page_size: 8 })?.catch(() => null) ?? Promise.resolve(null),
      ]).then(([compRes, notifRes]) => {
        setCompliance(compRes?.data ?? null)
        setNotifications(notifRes?.data ?? [])
      })
    } catch (err: any) {
      setError(err?.response?.data?.error?.message || 'Failed to load financial dashboard.')
    } finally {
      setLoading(false)
    }
  }

  if (!membership) {
    return (
      <div className="p-4 sm:p-6 lg:p-8">
        <EmptyState
          title="Organization not found"
          description="You do not have an active membership for this organization."
        />
      </div>
    )
  }

  const canCreate = canManageNgoFinance(user, membership.organization_id)

  async function handleMarkNotificationRead(notifId: string) {
    if (!organizationId) return
    setMarkingNotifId(notifId)
    try {
      const res = await integrationsApi.markOrgNotificationRead(organizationId, notifId)
      setNotifications((prev) => prev.map((n) => (n.id === notifId ? res.data : n)))
    } finally {
      setMarkingNotifId(null)
    }
  }

  const grantColumns: Array<TableColumn<GrantBreakdownRow>> = [
    {
      key: 'grant_name',
      header: 'Grant & Donor',
      render: (g) => (
        <div>
          <Link
            to={`/dashboard/${membership.organization_id}/grants/${g.grant_id}`}
            className="font-medium text-link hover:underline"
          >
            {g.grant_name}
          </Link>
          <p className="text-xs text-text-muted">
            {g.funding_source}
            {g.reporting_period ? ` · ${g.reporting_period}` : ''}
          </p>
        </div>
      ),
    },
    {
      key: 'status',
      header: 'Status',
      render: (g) => (
        <Badge
          label={g.status.toUpperCase()}
          variant={g.status === 'active' ? 'success' : 'default'}
        />
      ),
    },
    {
      key: 'award_amount',
      header: 'Awarded (INR)',
      align: 'right',
      render: (g) => <span className="font-medium">{formatINR(g.award_amount)}</span>,
    },
    {
      key: 'funds_received',
      header: 'Received (INR)',
      align: 'right',
      render: (g) => <span className="text-success font-medium">{formatINR(g.funds_received)}</span>,
    },
    {
      key: 'total_allocated',
      header: 'Allocated (INR)',
      align: 'right',
      render: (g) => <span>{formatINR(g.total_allocated)}</span>,
    },
    {
      key: 'undisbursed_award',
      header: 'Undisbursed (INR)',
      align: 'right',
      render: (g) => <span className="text-text-secondary">{formatINR(g.undisbursed_award)}</span>,
    },
    {
      key: 'recognized_expenditure',
      header: 'Recognized Spend (INR)',
      align: 'right',
      render: (g) => (
        <span className="font-semibold text-text-primary">
          {formatINR(g.recognized_expenditure)}
        </span>
      ),
    },
    {
      key: 'remaining_award',
      header: 'Remaining Award (INR)',
      align: 'right',
      render: (g) => <span className="text-text-secondary">{formatINR(g.remaining_award)}</span>,
    },
    {
      key: 'reconciliation',
      header: 'GrantTrace Status',
      render: (g) => {
        const rec = reconSummaries[g.grant_id]
        if (!rec || !rec.latest_run_id) {
          return (
            <Link
              to={`/dashboard/${membership.organization_id}/grants/${g.grant_id}/reconciliations`}
              className="text-xs text-link hover:underline"
            >
              Not evaluated →
            </Link>
          )
        }
        return (
          <div className="space-y-1">
            <div className="flex flex-wrap items-center gap-1">
              <Badge
                label={`${rec.finding_count} finding(s)`}
                variant={rec.finding_count > 0 ? 'warning' : 'success'}
              />
              {rec.is_stale && <Badge label="STALE" variant="warning" />}
            </div>
            <Link
              to={`/dashboard/${membership.organization_id}/grants/${g.grant_id}/reconciliations`}
              className="block text-[11px] text-link hover:underline"
            >
              Inspect ({rec.completed_at ? new Date(rec.completed_at).toLocaleDateString('en-IN') : rec.latest_run_status}) →
            </Link>
          </div>
        )
      },
    },
  ]

  const grantChartData = (summary?.grant_breakdown ?? []).map((g) => ({
    name: g.grant_name.length > 22 ? `${g.grant_name.slice(0, 22)}…` : g.grant_name,
    awarded: g.award_amount,
    received: g.funds_received,
    allocated: g.total_allocated,
    spent: g.recognized_expenditure,
  }))

  const categoryChartData = (summary?.category_allocations ?? []).map((c) => ({
    name: c.category,
    allocated: c.allocated_amount,
    spent: c.recognized_expenditure,
  }))

  return (
    <div className="p-4 sm:p-6 lg:p-8 space-y-6">
      {/* Page Header */}
      <PageHeader className="flex flex-wrap items-center justify-between gap-4 border-b border-border-default pb-4">
        <div>
          <h1 className="text-h1 font-semibold text-text-primary">{membership.organization_name}</h1>
          <p className="mt-1 text-sm text-text-secondary">
            Financial Foundation Overview · Role:{' '}
            <span className="font-medium text-text-primary">{membership.role}</span>
          </p>
        </div>
        {canCreate && (
          <div className="flex flex-wrap gap-2">
            <Link to={`/dashboard/${membership.organization_id}/projects`} className="secondary-action">Manage Projects</Link>
            <Link to={`/dashboard/${membership.organization_id}/grants`} className="secondary-action">Manage Grants &amp; Funding</Link>
            <Link to={`/dashboard/${membership.organization_id}/expenditures`} className="portal-action">Expenditure Ledger</Link>
          </div>
        )}
      </PageHeader>

      {/* Period Filter */}
      <form
        onSubmit={(e) => {
          e.preventDefault()
          setAppliedPeriod(reportingPeriod.trim())
          setAppliedStartDate(startDate)
          setAppliedEndDate(endDate)
        }}
        className="bg-surface-card border border-border-default rounded-lg p-4 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 items-end"
      >
        <Input
          id="dashboard-period-filter"
          label="Grant Reporting Period"
          placeholder="e.g. FY2026-27"
          value={reportingPeriod}
          onChange={(e) => setReportingPeriod(e.target.value)}
        />
        <Input
          id="dashboard-exp-start"
          label="Expense Date From"
          type="date"
          value={startDate}
          onChange={(e) => setStartDate(e.target.value)}
        />
        <Input
          id="dashboard-exp-end"
          label="Expense Date To"
          type="date"
          value={endDate}
          onChange={(e) => setEndDate(e.target.value)}
        />
        <div className="flex gap-2">
          <Button type="submit" variant="secondary">
            Apply Filter
          </Button>
          {(appliedPeriod || appliedStartDate || appliedEndDate) && (
            <Button
              variant="tertiary"
              onClick={() => {
                setReportingPeriod('')
                setStartDate('')
                setEndDate('')
                setAppliedPeriod('')
                setAppliedStartDate('')
                setAppliedEndDate('')
              }}
            >
              Clear
            </Button>
          )}
        </div>
      </form>

      {error && <ErrorPanel message={error} />}

      {loading ? (
        <div className="space-y-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            <LoadingSkeleton className="h-28" />
            <LoadingSkeleton className="h-28" />
            <LoadingSkeleton className="h-28" />
          </div>
          <LoadingSkeleton className="h-64" />
        </div>
      ) : summary ? (
        <>
          {/* KPI Metric Tiles */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            <FinancialMetricTile
              label="Total Awarded Amount"
              amount={summary.total_awarded}
              subtitle={`${summary.total_grants} grant(s) (${summary.active_grants} active) · ${summary.total_projects} project(s)`}
              emphasis="info"
            />
            <FinancialMetricTile
              label="Total Received Funds"
              amount={summary.total_received}
              subtitle={`Undisbursed award: ${formatINR(summary.undisbursed_award)}`}
              emphasis="primary"
            />
            <FinancialMetricTile
              label="Total Allocated Budget"
              amount={summary.total_allocated}
              subtitle={`Unallocated award: ${formatINR(summary.unallocated_award)}`}
            />
            <FinancialMetricTile
              label="Recognized Expenditure"
              amount={summary.recognized_expenditure}
              subtitle={
                summary.expenditure_status === 'posted_records_available'
                  ? `${summary.posted_expenditure_count} posted entry(ies) · ${
                      summary.award_utilization_pct
                        ? `${summary.award_utilization_pct}% of awarded`
                        : '—'
                    } · ${
                      summary.received_utilization_pct
                        ? `${summary.received_utilization_pct}% of received`
                        : '—'
                    }`
                  : 'No posted expenditure recorded yet'
              }
              emphasis="primary"
            />
            <FinancialMetricTile
              label="Remaining Award"
              amount={summary.remaining_award}
              subtitle="Total awarded minus recognized expenditure"
              emphasis="info"
            />
            <FinancialMetricTile
              label="Remaining Received Funds"
              amount={summary.remaining_received_funds}
              subtitle="Actual funds received minus recognized expenditure"
              emphasis="warning"
            />
          </div>

          {/* Charts (with accessible data table toggle built into FinancialChart) */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card title="Grant-wise Funding &amp; Spend Summary">
              <FinancialChart
                title="Awarded vs. Received vs. Allocated vs. Recognized Spend"
                unitLabel="INR (₹)"
                periodLabel={appliedPeriod || 'All reporting periods'}
                data={grantChartData}
                series={[
                  { key: 'awarded', label: 'Awarded', color: '#315F86' },
                  { key: 'received', label: 'Received', color: '#16675B' },
                  { key: 'allocated', label: 'Allocated', color: '#72618D' },
                  { key: 'spent', label: 'Recognized Spend', color: '#8B6A35' },
                ]}
                emptyMessage="No grants recorded for this filter."
              />
            </Card>
            <Card title="Category Budget vs. Actual Spend">
              <FinancialChart
                title="Allocated Budget vs. Recognized Expenditure by Category"
                unitLabel="INR (₹)"
                periodLabel={appliedPeriod || 'All reporting periods'}
                data={categoryChartData}
                series={[
                  { key: 'allocated', label: 'Allocated', color: '#315F86' },
                  { key: 'spent', label: 'Recognized Spend', color: '#16675B' },
                ]}
                emptyMessage="No budget allocations or posted expenditures yet."
              />
            </Card>
          </div>

          {/* Project-wise Breakdown */}
          {summary.project_breakdown.length > 0 && (
            <Card title="Project-wise Allocation &amp; Expenditure">
              <DataTable
                caption="Project Expenditure Summary"
                unitLabel="INR (₹)"
                columns={[
                  {
                    key: 'project_name',
                    header: 'Project',
                    render: (p) => (
                      <Link
                        to={`/dashboard/${membership.organization_id}/projects/${p.project_id}`}
                        className="font-medium text-link hover:underline"
                      >
                        {p.project_name}
                      </Link>
                    ),
                  },
                  {
                    key: 'total_allocated',
                    header: 'Allocated (INR)',
                    align: 'right',
                    render: (p) => <span>{formatINR(p.total_allocated)}</span>,
                  },
                  {
                    key: 'recognized_expenditure',
                    header: 'Recognized Spend (INR)',
                    align: 'right',
                    render: (p) => (
                      <span className="font-semibold">{formatINR(p.recognized_expenditure)}</span>
                    ),
                  },
                  {
                    key: 'count',
                    header: 'Posted Entries',
                    align: 'right',
                    render: (p) => <span>{p.posted_expenditure_count}</span>,
                  },
                ]}
                rows={summary.project_breakdown}
                keyExtractor={(p) => p.project_id}
                emptyMessage="No project expenditure data available."
              />
            </Card>
          )}

          {/* Grant Breakdown Table */}
          <Card title="Grant-wise Financial Breakdown">
            <DataTable
              caption="Organization Grant Breakdown"
              unitLabel="INR (₹)"
              periodLabel={appliedPeriod || 'All periods'}
              columns={grantColumns}
              rows={summary.grant_breakdown}
              keyExtractor={(g) => g.grant_id}
              emptyMessage="No grants added yet."
            />
          </Card>

          {/* Compliance & Evidence Readiness Checklist + Workflow Notifications */}
          {(compliance || notifications.length > 0) && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
              {compliance && (
                <Card
                  title="Compliance &amp; Evidence Readiness"
                  subtitle={compliance.disclaimer}
                >
                  <div className="flex flex-wrap gap-2 mb-3 text-xs">
                    <Badge label={`Ready: ${compliance.summary_counts.ready}`} variant="success" />
                    <Badge
                      label={`Attention: ${compliance.summary_counts.attention_required}`}
                      variant={compliance.summary_counts.attention_required > 0 ? 'warning' : 'default'}
                    />
                    <Badge label={`Incomplete: ${compliance.summary_counts.incomplete}`} variant="info" />
                  </div>
                  <div className="divide-y divide-border-default">
                    {compliance.checks.map((chk) => (
                      <div key={chk.key} className="py-2.5 flex items-start justify-between gap-3 text-xs">
                        <div>
                          <Link to={chk.action_path} className="font-semibold text-link hover:underline">
                            {chk.label}
                          </Link>
                          <p className="text-text-secondary mt-0.5">{chk.detail}</p>
                        </div>
                        <Badge
                          label={chk.status.replace('_', ' ').toUpperCase()}
                          variant={
                            chk.status === 'ready'
                              ? 'success'
                              : chk.status === 'attention_required'
                              ? 'warning'
                              : 'default'
                          }
                        />
                      </div>
                    ))}
                  </div>
                </Card>
              )}

              <Card
                title="Workflow Notifications"
                subtitle="Review clarifications, disclosure status updates, and outbox delivery posture"
              >
                {notifications.length === 0 ? (
                  <p className="text-sm text-text-muted">No workflow notifications recorded for this organization yet.</p>
                ) : (
                  <div className="divide-y divide-border-default">
                    {notifications.map((n) => (
                      <div key={n.id} className="py-2.5 flex items-start justify-between gap-3 text-xs">
                        <div className="space-y-0.5">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-semibold text-text-primary">{n.subject}</span>
                            {!n.read_at && <Badge label="UNREAD" variant="info" />}
                          </div>
                          <p className="text-text-secondary">{n.payload_summary}</p>
                          <p className="text-[11px] text-text-muted">
                            {n.status === 'captured_local'
                              ? 'Captured locally (not emailed externally)'
                              : n.status}{' '}
                            · {new Date(n.created_at).toLocaleString('en-IN')}
                          </p>
                        </div>
                        {!n.read_at && (
                          <Button
                            size="sm"
                            variant="secondary"
                            isLoading={markingNotifId === n.id}
                            onClick={() => void handleMarkNotificationRead(n.id)}
                          >
                            Mark Read
                          </Button>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </Card>
            </div>
          )}

          {/* Recent Authorized Financial & Governance Activity */}
          <Card
            title="Recent Authorized Activity"
            subtitle="Append-only audit trail for projects, grants, receipts, allocations, and governance"
          >
            {auditEvents.length === 0 ? (
              <p className="text-sm text-text-muted">No recorded audit events yet.</p>
            ) : (
              <div className="divide-y divide-border-default">
                {auditEvents.map((ev) => (
                  <div key={ev.id} className="py-3 flex flex-wrap items-center justify-between gap-2 text-sm">
                    <div>
                      <span className="font-medium text-text-primary">{ev.event_type}</span>
                      <span className="text-text-muted text-xs ml-2">
                        ({ev.entity_type} · {ev.actor_display_name || 'System'})
                      </span>
                    </div>
                    <span className="text-xs text-text-muted">
                      {new Date(ev.created_at).toLocaleString('en-IN')}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </Card>
        </>
      ) : null}
    </div>
  )
}
