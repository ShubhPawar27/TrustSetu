import { PageHeader } from '@/components/PageHeader'
import { useEffect, useState } from 'react'
import { Link, useLocation, useParams } from 'react-router-dom'
import {
  reconciliationApi,
  type FindingDetailDto,
  type FindingRecordDto,
} from '@/lib/api'
import { useAuth } from '@/features/auth/AuthContext'
import { formatINR } from '@/lib/permissions'
import { Alert } from '@/components/Alert'
import { Badge } from '@/components/Badge'
import { Button } from '@/components/Button'
import { Card } from '@/components/Card'
import { DataTable, type TableColumn } from '@/components/DataTable'
import { ErrorPanel } from '@/components/ErrorPanel'
import { FinancialMetricTile } from '@/components/FinancialMetricTile'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import { ReviewCaseStatusBadge } from '@/components/ReviewCaseBadge'
import { ExplainMyAlertPanel } from '@/components/explainmyalert/ExplainMyAlertPanel'

function roleVariant(role: string): 'default' | 'info' | 'warning' {
  if (role === 'subject') return 'warning'
  if (role === 'comparison') return 'info'
  return 'default'
}

export function FindingDetailPage() {
  const { organizationId, findingId } = useParams<{
    organizationId: string
    runId: string
    findingId: string
  }>()
  const location = useLocation()
  const { user } = useAuth()
  const orgId = organizationId || user?.organization_memberships?.[0]?.organization_id || ''
  const isReviewerRoute = location.pathname.startsWith('/review')
  const basePath = isReviewerRoute ? `/review/organizations/${orgId}` : `/dashboard/${orgId}`

  const [finding, setFinding] = useState<FindingDetailDto | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [creatingCase, setCreatingCase] = useState(false)
  const [caseError, setCaseError] = useState<string | null>(null)

  useEffect(() => {
    if (!orgId || !findingId) {
      setError('Missing organization or finding identifier.')
      setLoading(false)
      return
    }
    loadFinding()
  }, [orgId, findingId])

  async function loadFinding() {
    if (!orgId || !findingId) return
    setLoading(true)
    setError(null)
    try {
      const res = await reconciliationApi.getFinding(orgId, findingId)
      setFinding(res.data)
    } catch (err: any) {
      setError(err?.response?.data?.error?.message || 'Failed to load finding details.')
    } finally {
      setLoading(false)
    }
  }

  async function handleOpenReviewCase() {
    if (!finding) return
    setCreatingCase(true)
    setCaseError(null)
    try {
      const res = await reconciliationApi.createCaseForFinding(orgId, finding.id)
      setFinding((prev) =>
        prev
          ? {
              ...prev,
              review_case_id: res.data.id,
              review_case_status: res.data.status,
            }
          : prev
      )
    } catch (err: any) {
      setCaseError(err?.response?.data?.error?.message || 'Failed to open review case.')
    } finally {
      setCreatingCase(false)
    }
  }

  if (loading) {
    return (
      <div className="page-layout space-y-4">
        <LoadingSkeleton className="h-10 w-80" />
        <LoadingSkeleton className="h-44" />
      </div>
    )
  }

  if (error || !finding) {
    return (
      <div className="page-layout space-y-4">
        <Link to={`${basePath}/grants`} className="text-sm text-link hover:underline">
          ← Back to Grants
        </Link>
        <ErrorPanel message={error || 'Finding not found.'} />
      </div>
    )
  }

  const backToReconciliation = finding.grant_id
    ? `${basePath}/grants/${finding.grant_id}/reconciliations`
    : `${basePath}/grants`

  const recordColumns: Array<TableColumn<FindingRecordDto>> = [
    {
      key: 'role',
      header: 'Role',
      render: (r) => <Badge label={r.record_role.toUpperCase()} variant={roleVariant(r.record_role)} />,
    },
    {
      key: 'type',
      header: 'Record Type',
      render: (r) => (
        <span className="font-medium text-text-primary">
          {r.record_detail?.type?.replace(/_/g, ' ') ||
            (r.expenditure_id
              ? 'expenditure'
              : r.budget_allocation_id
              ? 'budget allocation'
              : r.document_version_id
              ? 'document version'
              : 'funding receipt')}
        </span>
      ),
    },
    {
      key: 'reference',
      header: 'Reference & Details',
      render: (r) => {
        const d = r.record_detail
        if (r.expenditure_id) {
          return (
            <div className="space-y-0.5">
              <Link
                to={`${basePath}/expenditures/${r.expenditure_id}`}
                className="font-medium text-link hover:underline"
              >
                {d?.transaction_reference || r.expenditure_id}
              </Link>
              {d && (
                <p className="text-xs text-text-secondary">
                  {d.expense_date} · {d.category}
                  {d.invoice_reference ? ` · Invoice: ${d.invoice_reference}` : ''} ·{' '}
                  {d.status?.toUpperCase()}
                </p>
              )}
            </div>
          )
        }
        if (r.document_version_id) {
          return (
            <div className="space-y-0.5">
              {d?.document_id ? (
                <Link
                  to={`${basePath}/documents/${d.document_id}`}
                  className="font-medium text-link hover:underline"
                >
                  {d.document_title || d.original_filename || r.document_version_id}
                </Link>
              ) : (
                <span className="font-medium">{r.document_version_id}</span>
              )}
              {d && (
                <p className="text-xs text-text-secondary">
                  Version v{d.version_number} · {d.original_filename} · Status:{' '}
                  {d.processing_status?.toUpperCase()}
                </p>
              )}
            </div>
          )
        }
        if (r.budget_allocation_id) {
          return (
            <div className="space-y-0.5">
              <span className="font-medium text-text-primary">
                {d?.category || 'Allocation'} (Rev {d?.revision_number ?? '—'})
              </span>
              <p className="text-xs text-text-muted">ID: {r.budget_allocation_id}</p>
            </div>
          )
        }
        return <span className="text-xs text-text-secondary">{r.funding_receipt_id || r.id}</span>
      },
    },
    {
      key: 'amount',
      header: 'Amount (INR)',
      align: 'right',
      render: (r) => {
        const amt = r.record_detail?.amount ?? r.record_detail?.allocated_amount
        return <span className="font-semibold">{amt != null ? formatINR(amt) : '—'}</span>
      },
    },
  ]

  const calcEntries = Object.entries(finding.calculation_details || {})

  return (
    <div className="page-layout space-y-6">
      {/* Header */}
      <PageHeader className="border-b border-border-default pb-4 flex flex-wrap items-start justify-between gap-4">
        <div>
          <Link to={backToReconciliation} className="text-xs font-medium text-link hover:underline">
            ← Back to GrantTrace Reconciliation
          </Link>
          <div className="flex flex-wrap items-center gap-3 mt-1">
            <h1 className="text-h1 font-semibold text-text-primary">Finding Breakdown</h1>
            <Badge label={finding.rule_code} variant="warning" />
            <Badge label={`Rule v${finding.rule_version}`} variant="info" />
            {finding.review_case_status && (
              <ReviewCaseStatusBadge status={finding.review_case_status} />
            )}
          </div>
          <p className="text-xs text-text-muted mt-1">
            Evaluated at {new Date(finding.created_at).toLocaleString('en-IN')} · Fingerprint:{' '}
            <code>{finding.finding_fingerprint}</code>
          </p>
        </div>

        <div className="flex items-center gap-2">
          {finding.review_case_id ? (
            <Link
              to={
                isReviewerRoute
                  ? `/review/cases/${finding.review_case_id}`
                  : `/dashboard/${orgId}/clarifications/${finding.review_case_id}`
              }
              className="px-3.5 py-2 text-xs font-medium bg-brand-primary text-white rounded-md hover:bg-brand-primary/90"
            >
              Open Review Case →
            </Link>
          ) : (
            <Button
              size="sm"
              variant="secondary"
              disabled={creatingCase}
              onClick={() => void handleOpenReviewCase()}
            >
              {creatingCase ? 'Opening Review Case...' : 'Open Review Case'}
            </Button>
          )}
        </div>
      </PageHeader>

      {caseError && <ErrorPanel message={caseError} />}

      {/* Required Static Disclaimer */}
      <Alert
        variant="warning"
        message="This finding is a review candidate and does not establish fraud or misconduct."
      />

      {/* Neutral Explanation */}
      <Card title="Neutral Finding Summary">
        <p className="text-sm text-text-primary leading-relaxed">{finding.summary}</p>
      </Card>

      {/* Phase 15.3 ExplainMyAlert Evidence-Grounded Breakdown */}
      <ExplainMyAlertPanel
        organizationId={orgId}
        findingId={finding.id}
        mode={isReviewerRoute ? 'reviewer' : 'ngo'}
      />

      {/* Financial Comparison Tiles (when numeric operands exist) */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <FinancialMetricTile
          label="Observed Amount"
          amount={finding.observed_amount}
          subtitle={finding.observed_amount == null ? 'Not applicable for this rule' : 'INR'}
          emphasis="default"
        />
        <FinancialMetricTile
          label="Expected Amount"
          amount={finding.expected_amount}
          subtitle={finding.expected_amount == null ? 'Not applicable for this rule' : 'INR'}
          emphasis="info"
        />
        <FinancialMetricTile
          label="Difference Amount"
          amount={finding.difference_amount}
          subtitle={finding.difference_amount == null ? 'Not applicable for this rule' : 'INR variance'}
          emphasis="warning"
        />
      </div>

      {/* Supporting Records */}
      <Card
        title="Supporting Evidence &amp; Ledger Records"
        subtitle="Exact records linked to this deterministic finding"
      >
        <DataTable
          caption="Supporting Records"
          unitLabel="INR (₹)"
          columns={recordColumns}
          rows={finding.finding_records}
          keyExtractor={(r) => r.id}
          emptyMessage="No individual sub-records linked (grant-level aggregate balance comparison)."
        />
      </Card>

      {/* Deterministic Calculation Breakdown */}
      <Card
        title="Deterministic Calculation Details"
        subtitle="Exact inputs and intermediate values recorded at evaluation time"
      >
        {calcEntries.length === 0 ? (
          <p className="text-sm text-text-muted">No calculation parameters recorded.</p>
        ) : (
          <dl className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-sm">
            {calcEntries.map(([key, value]) => (
              <div
                key={key}
                className="bg-surface-subtle/50 border border-border-default rounded-md px-3 py-2"
              >
                <dt className="text-xs font-medium text-text-muted uppercase tracking-wide">
                  {key.replace(/_/g, ' ')}
                </dt>
                <dd className="mt-0.5 text-text-primary break-words font-mono text-xs">
                  {value == null
                    ? 'null'
                    : typeof value === 'object'
                    ? JSON.stringify(value)
                    : String(value)}
                </dd>
              </div>
            ))}
          </dl>
        )}
      </Card>

      {/* Known Limitations Note */}
      <Card title="Evaluation Scope &amp; Known Limitations">
        <ul className="list-disc pl-5 space-y-1 text-xs text-text-secondary">
          <li>
            GrantTrace evaluates posted financial records, current budget allocations (`is_current=true`),
            evidence link metadata, and submitted reported balances deterministically.
          </li>
          <li>
            Draft, superseded, and voided expenditures are excluded from recognized totals and rule
            checks so historical corrections are preserved without duplicate findings.
          </li>
          <li>
            Automated checks cannot verify physical authenticity of invoices, bank statements, or
            off-system intent; human reviewer assessment is required for adjudication.
          </li>
        </ul>
      </Card>
    </div>
  )
}
