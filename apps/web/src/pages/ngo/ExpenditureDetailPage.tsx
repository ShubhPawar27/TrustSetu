import { PageHeader } from '@/components/PageHeader'
import { useEffect, useState } from 'react'
import { Link, useLocation, useNavigate, useParams } from 'react-router-dom'
import {
  expendituresApi,
  grantsApi,
  projectsApi,
  type ExpenditureDetailResponseDto,
  type GrantDto,
  type ProjectDto,
} from '@/lib/api'
import { useAuth } from '@/features/auth/AuthContext'
import { canManageNgoFinance, formatINR, getNgoMemberships } from '@/lib/permissions'
import { Alert } from '@/components/Alert'
import { Badge } from '@/components/Badge'
import { Button } from '@/components/Button'
import { Card } from '@/components/Card'
import { EntityEvidenceSection } from '@/components/EntityEvidenceSection'
import { ErrorPanel } from '@/components/ErrorPanel'
import { FinancialMetricTile } from '@/components/FinancialMetricTile'
import { Input, Select, Textarea } from '@/components/FormField'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import { Modal } from '@/components/Modal'
import { expenditureStatusBadgeVariant } from './ExpendituresPage'

export function ExpenditureDetailPage() {
  const { organizationId, expenditureId } = useParams<{
    organizationId: string
    expenditureId: string
  }>()
  const location = useLocation()
  const navigate = useNavigate()
  const { user } = useAuth()
  const isReviewerRoute = location.pathname.startsWith('/review/')
  const memberships = getNgoMemberships(user)
  const orgId = organizationId ?? memberships[0]?.organization_id ?? ''
  const basePath = isReviewerRoute ? `/review/organizations/${orgId}` : `/dashboard/${orgId}`
  const canWrite = !isReviewerRoute && canManageNgoFinance(user, orgId)

  const [detail, setDetail] = useState<ExpenditureDetailResponseDto | null>(null)
  const [grants, setGrants] = useState<GrantDto[]>([])
  const [projects, setProjects] = useState<ProjectDto[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [successMsg, setSuccessMsg] = useState<string | null>(null)

  // Draft Edit Modal
  const [showEditDraft, setShowEditDraft] = useState(false)
  const [savingDraft, setSavingDraft] = useState(false)
  const [draftError, setDraftError] = useState<string | null>(null)
  const [draftForm, setDraftForm] = useState({
    grant_id: '',
    project_id: '',
    transaction_reference: '',
    invoice_reference: '',
    expense_date: '',
    category: '',
    amount: '',
    description: '',
  })

  // Post / Void Confirmation
  const [transitionTarget, setTransitionTarget] = useState<'posted' | 'void' | null>(null)
  const [transitioning, setTransitioning] = useState(false)

  // Historical Correction Modal (with explicit confirmation step)
  const [showCorrectModal, setShowCorrectModal] = useState(false)
  const [confirmStep, setConfirmStep] = useState(false)
  const [correcting, setCorrecting] = useState(false)
  const [correctError, setCorrectError] = useState<string | null>(null)
  const [corrForm, setCorrForm] = useState({
    grant_id: '',
    project_id: '',
    transaction_reference: '',
    invoice_reference: '',
    expense_date: '',
    category: '',
    amount: '',
    description: '',
    correction_reason: '',
    carry_forward_evidence: true,
    idempotency_key: '',
  })

  const loadDetail = async () => {
    if (!orgId || !expenditureId) return
    setLoading(true)
    setError(null)
    try {
      const res = await expendituresApi.get(orgId, expenditureId)
      setDetail(res)
      const e = res.data
      setDraftForm({
        grant_id: e.grant_id,
        project_id: e.project_id,
        transaction_reference: e.transaction_reference,
        invoice_reference: e.invoice_reference ?? '',
        expense_date: e.expense_date,
        category: e.category,
        amount: e.amount,
        description: e.description,
      })
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(apiErr || 'Unable to load expenditure details.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadDetail()
  }, [orgId, expenditureId])

  useEffect(() => {
    if (!orgId || !canWrite) return
    void Promise.all([
      grantsApi.list(orgId, { page_size: 100 }).then((r) => setGrants(r.data)),
      projectsApi.list(orgId, { page_size: 100 }).then((r) => setProjects(r.data)),
    ]).catch((err: unknown) => {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setDraftError((prev) => prev || apiErr || 'Unable to load grants and projects for selection.')
    })
  }, [orgId, canWrite])

  const handleSaveDraft = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!expenditureId) return
    setSavingDraft(true)
    setDraftError(null)
    try {
      await expendituresApi.updateDraft(orgId, expenditureId, {
        grant_id: draftForm.grant_id,
        project_id: draftForm.project_id,
        transaction_reference: draftForm.transaction_reference.trim(),
        invoice_reference: draftForm.invoice_reference.trim() || null,
        expense_date: draftForm.expense_date,
        category: draftForm.category.trim(),
        amount: draftForm.amount.trim(),
        description: draftForm.description.trim(),
      })
      setShowEditDraft(false)
      setSuccessMsg('Draft expenditure updated.')
      await loadDetail()
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setDraftError(apiErr || 'Unable to update draft expenditure.')
    } finally {
      setSavingDraft(false)
    }
  }

  const handleTransition = async () => {
    if (!expenditureId || !transitionTarget) return
    setTransitioning(true)
    try {
      await expendituresApi.updateDraft(orgId, expenditureId, { status: transitionTarget })
      setTransitionTarget(null)
      setSuccessMsg(
        transitionTarget === 'posted'
          ? 'Expenditure posted. Recognized grant balances have been updated.'
          : 'Draft expenditure marked void (excluded from recognized spend).'
      )
      await loadDetail()
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(apiErr || 'Status transition failed.')
      setTransitionTarget(null)
    } finally {
      setTransitioning(false)
    }
  }

  const openCorrectionModal = () => {
    if (!detail) return
    const e = detail.data
    setCorrectError(null)
    setConfirmStep(false)
    setCorrForm({
      grant_id: e.grant_id,
      project_id: e.project_id,
      transaction_reference: e.transaction_reference,
      invoice_reference: e.invoice_reference ?? '',
      expense_date: e.expense_date,
      category: e.category,
      amount: e.amount,
      description: e.description,
      correction_reason: '',
      carry_forward_evidence: true,
      idempotency_key: `corr-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    })
    setShowCorrectModal(true)
  }

  const handleCorrectionSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!expenditureId) return
    if (!confirmStep) {
      if (!corrForm.correction_reason.trim()) {
        setCorrectError('A clear correction rationale is required.')
        return
      }
      setCorrectError(null)
      setConfirmStep(true)
      return
    }
    setCorrecting(true)
    setCorrectError(null)
    try {
      const res = await expendituresApi.correct(orgId, expenditureId, {
        grant_id: corrForm.grant_id,
        project_id: corrForm.project_id,
        transaction_reference: corrForm.transaction_reference.trim(),
        invoice_reference: corrForm.invoice_reference.trim() || null,
        expense_date: corrForm.expense_date,
        category: corrForm.category.trim(),
        amount: corrForm.amount.trim(),
        currency: 'INR',
        description: corrForm.description.trim(),
        correction_reason: corrForm.correction_reason.trim(),
        carry_forward_evidence: corrForm.carry_forward_evidence,
        idempotency_key: corrForm.idempotency_key,
      })
      setShowCorrectModal(false)
      navigate(`${basePath}/expenditures/${res.data.replacement.id}`, {
        state: {
          correctionNotice: `Historical correction posted: original record marked Superseded and replaced by ${res.data.replacement.transaction_reference} (${formatINR(res.data.replacement.amount)}).`,
        },
      })
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setCorrectError(apiErr || 'Unable to submit historical correction.')
      setConfirmStep(false)
    } finally {
      setCorrecting(false)
    }
  }

  if (loading) return <div className="page-layout"><LoadingSkeleton className="h-64 w-full" /></div>
  if (error || !detail) {
    return (
      <div className="page-layout space-y-3">
        <ErrorPanel message={error || 'Expenditure not found.'} />
        <Link to={`${basePath}/expenditures`} className="text-sm text-link hover:underline">
          ← Back to Expenditure Ledger
        </Link>
      </div>
    )
  }

  const exp = detail.data
  const gs = detail.grant_summary
  const routeNotice = (location.state as { correctionNotice?: string } | null)?.correctionNotice

  return (
    <div className="page-layout space-y-6">
      <PageHeader className="flex flex-wrap items-start justify-between gap-4 border-b border-border-default pb-4">
        <div>
          <Link to={`${basePath}/expenditures`} className="text-xs font-medium text-link hover:underline">
            ← Expenditure Ledger
          </Link>
          <div className="flex flex-wrap items-center gap-3 mt-1">
            <h1 className="text-h1 font-semibold text-text-primary">{exp.transaction_reference}</h1>
            <Badge label={exp.status.toUpperCase()} variant={expenditureStatusBadgeVariant(exp.status)} />
          </div>
          <p className="text-sm text-text-secondary mt-1">
            {exp.grant_name || exp.grant_id} · {exp.project_name || exp.project_id} ·{' '}
            {exp.expense_date}
            {exp.invoice_reference ? ` · Invoice Ref: ${exp.invoice_reference}` : ''}
          </p>
        </div>

        {canWrite && exp.status === 'draft' && (
          <div className="flex flex-wrap gap-2">
            <Button variant="secondary" onClick={() => setShowEditDraft(true)}>
              Edit Draft
            </Button>
            <Button variant="destructive" onClick={() => setTransitionTarget('void')}>
              Void Draft
            </Button>
            <Button variant="primary" onClick={() => setTransitionTarget('posted')}>
              Post Expenditure
            </Button>
          </div>
        )}

        {canWrite && exp.status === 'posted' && (
          <Button variant="primary" onClick={openCorrectionModal}>
            Create Historical Correction
          </Button>
        )}
      </PageHeader>

      {(successMsg || routeNotice) && (
        <Alert
          variant="success"
          message={successMsg || routeNotice || ''}
          onDismiss={() => setSuccessMsg(null)}
        />
      )}

      {exp.status === 'posted' && (
        <Alert
          variant="info"
          message="Posted financial records are immutable and cannot be edited in place. Use 'Create Historical Correction' to supersede this entry with a replacement record and preserve full history."
        />
      )}

      {exp.status === 'superseded' && (
        <Alert
          variant="warning"
          message="This historical entry has been superseded and is excluded from current recognized expenditure. Original amounts and attached evidence remain preserved."
        />
      )}

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <FinancialMetricTile
          label="Entry Amount"
          amount={exp.amount}
          subtitle={`Status: ${exp.status.toUpperCase()} · Category: ${exp.category}`}
          emphasis={exp.status === 'posted' ? 'primary' : 'default'}
        />
        {gs && (
          <>
            <FinancialMetricTile
              label="Grant Recognized Spend"
              amount={gs.recognized_expenditure}
              subtitle={
                gs.award_utilization_pct
                  ? `${gs.award_utilization_pct}% of awarded grant`
                  : 'No posted spend yet'
              }
              emphasis="info"
            />
            <FinancialMetricTile
              label="Grant Remaining Award"
              amount={gs.remaining_award}
              subtitle="Awarded minus recognized spend"
            />
            <FinancialMetricTile
              label="Grant Remaining Received"
              amount={gs.remaining_received_funds}
              subtitle="Actual received minus recognized spend"
            />
          </>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card title="Expenditure Record Details">
          <dl className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
            <div>
              <dt className="text-xs font-semibold text-text-muted uppercase">Grant</dt>
              <dd className="mt-0.5">
                <Link to={`${basePath}/grants/${exp.grant_id}`} className="text-link hover:underline">
                  {exp.grant_name || exp.grant_id}
                </Link>
              </dd>
            </div>
            <div>
              <dt className="text-xs font-semibold text-text-muted uppercase">Project</dt>
              <dd className="mt-0.5">
                <Link to={`${basePath}/projects/${exp.project_id}`} className="text-link hover:underline">
                  {exp.project_name || exp.project_id}
                </Link>
              </dd>
            </div>
            <div>
              <dt className="text-xs font-semibold text-text-muted uppercase">Transaction Reference</dt>
              <dd className="mt-0.5 font-mono">{exp.transaction_reference}</dd>
            </div>
            <div>
              <dt className="text-xs font-semibold text-text-muted uppercase">Invoice Reference</dt>
              <dd className="mt-0.5 font-mono">{exp.invoice_reference || 'Not recorded'}</dd>
            </div>
            <div>
              <dt className="text-xs font-semibold text-text-muted uppercase">Expense Date</dt>
              <dd className="mt-0.5">{exp.expense_date}</dd>
            </div>
            <div>
              <dt className="text-xs font-semibold text-text-muted uppercase">Category</dt>
              <dd className="mt-0.5">{exp.category}</dd>
            </div>
            <div className="sm:col-span-2">
              <dt className="text-xs font-semibold text-text-muted uppercase">Description</dt>
              <dd className="mt-0.5 whitespace-pre-line">{exp.description}</dd>
            </div>
            {exp.correction_reason && (
              <div className="sm:col-span-2 p-3 rounded bg-surface-subtle border border-border-default">
                <dt className="text-xs font-semibold text-text-muted uppercase">
                  Correction Rationale
                </dt>
                <dd className="mt-1 text-text-primary">{exp.correction_reason}</dd>
              </div>
            )}
            {(exp.import_batch_id || exp.origin_import_batch_id) && (
              <div className="sm:col-span-2 p-3 rounded bg-surface-subtle border border-border-default space-y-1.5">
                <dt className="text-xs font-semibold text-text-muted uppercase">
                  CSV Source Provenance
                </dt>
                <dd className="text-xs text-text-primary space-y-1">
                  <p>
                    <strong>Import Batch:</strong>{' '}
                    <Link
                      to={`${basePath}/imports?batch=${exp.import_batch_id || exp.origin_import_batch_id}`}
                      className="font-mono text-link hover:underline"
                    >
                      {exp.import_batch_id || exp.origin_import_batch_id}
                    </Link>
                  </p>
                  <p>
                    <strong>Original CSV File:</strong>{' '}
                    {exp.import_batch_filename || exp.origin_import_filename || 'Private CSV batch'} ·{' '}
                    <strong>Source Row Number:</strong> #
                    {exp.source_row_number ?? exp.origin_source_row_number}
                  </p>
                  {(exp.import_committed_at || exp.origin_import_committed_at) && (
                    <p>
                      <strong>Import Committed At:</strong>{' '}
                      {new Date(
                        (exp.import_committed_at || exp.origin_import_committed_at)!
                      ).toLocaleString('en-IN')}
                    </p>
                  )}
                  <p className="text-text-muted">
                    {exp.import_batch_id
                      ? 'Self-reported operational CSV row; CSV import does not serve as independent external verification.'
                      : 'Provenance preserved from the original imported row across historical correction.'}
                  </p>
                </dd>
              </div>
            )}
          </dl>
        </Card>

        <Card
          title={`Historical Correction Chain (${detail.correction_chain.length})`}
          subtitle="Immutable lineage across superseded originals and active replacement"
        >
          <ol className="space-y-3">
            {detail.correction_chain.map((node, index) => {
              const isCurrentView = node.id === exp.id
              return (
                <li
                  key={node.id}
                  className={`p-3 rounded-lg border ${
                    isCurrentView
                      ? 'border-brand-primary bg-brand-soft/20'
                      : 'border-border-default bg-surface-card'
                  }`}
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-semibold text-text-muted">#{index + 1}</span>
                      <Link
                        to={`${basePath}/expenditures/${node.id}`}
                        className="text-sm font-semibold text-link hover:underline"
                      >
                        {node.transaction_reference}
                      </Link>
                      <Badge
                        label={node.status.toUpperCase()}
                        variant={expenditureStatusBadgeVariant(node.status)}
                      />
                    </div>
                    <span className="text-sm font-semibold font-tabular">
                      {formatINR(node.amount)}
                    </span>
                  </div>
                  {node.correction_reason && (
                    <p className="text-xs text-text-secondary mt-1">
                      Reason: {node.correction_reason}
                    </p>
                  )}
                </li>
              )
            })}
          </ol>
        </Card>
      </div>

      {/* Linked Private Evidence (disabled mutation when superseded/void to preserve historical state) */}
      <EntityEvidenceSection
        orgId={orgId}
        targetType="expenditure"
        targetId={exp.id}
        targetLabel={exp.transaction_reference}
        canEdit={canWrite && (exp.status === 'draft' || exp.status === 'posted')}
        basePath={basePath}
      />

      {/* Modal: Edit Draft */}
      <Modal
        isOpen={showEditDraft}
        onClose={() => {
          if (!savingDraft) setShowEditDraft(false)
        }}
        title="Edit Draft Expenditure"
        maxWidthClass="max-w-2xl"
      >
        <form onSubmit={handleSaveDraft} className="space-y-4">
          {draftError && <Alert variant="danger" message={draftError} />}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Select
              id="edit-exp-grant"
              label="Grant"
              value={draftForm.grant_id}
              onChange={(e) => setDraftForm({ ...draftForm, grant_id: e.target.value })}
            >
              {grants.map((g) => (
                <option key={g.id} value={g.id}>
                  {g.grant_name}
                </option>
              ))}
            </Select>
            <Select
              id="edit-exp-project"
              label="Project"
              value={draftForm.project_id}
              onChange={(e) => setDraftForm({ ...draftForm, project_id: e.target.value })}
            >
              {projects.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.name}
                </option>
              ))}
            </Select>
            <Input
              id="edit-exp-txn"
              label="Transaction Reference"
              required
              value={draftForm.transaction_reference}
              onChange={(e) =>
                setDraftForm({ ...draftForm, transaction_reference: e.target.value })
              }
            />
            <Input
              id="edit-exp-inv"
              label="Invoice Reference"
              value={draftForm.invoice_reference}
              onChange={(e) => setDraftForm({ ...draftForm, invoice_reference: e.target.value })}
            />
            <Input
              id="edit-exp-date"
              label="Expense Date"
              type="date"
              required
              value={draftForm.expense_date}
              onChange={(e) => setDraftForm({ ...draftForm, expense_date: e.target.value })}
            />
            <Input
              id="edit-exp-amount"
              label="Amount (INR)"
              required
              currencyPrefix
              value={draftForm.amount}
              onChange={(e) => setDraftForm({ ...draftForm, amount: e.target.value })}
            />
            <div className="md:col-span-2">
              <Input
                id="edit-exp-cat"
                label="Category"
                required
                value={draftForm.category}
                onChange={(e) => setDraftForm({ ...draftForm, category: e.target.value })}
              />
            </div>
            <div className="md:col-span-2">
              <Textarea
                id="edit-exp-desc"
                label="Description"
                required
                value={draftForm.description}
                onChange={(e) => setDraftForm({ ...draftForm, description: e.target.value })}
              />
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" disabled={savingDraft} onClick={() => setShowEditDraft(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" isLoading={savingDraft} loadingText="Saving...">
              Save Draft Changes
            </Button>
          </div>
        </form>
      </Modal>

      {/* Modal: Confirm Post / Void */}
      <Modal
        isOpen={Boolean(transitionTarget)}
        onClose={() => {
          if (!transitioning) setTransitionTarget(null)
        }}
        title={transitionTarget === 'posted' ? 'Confirm Expenditure Posting' : 'Confirm Void Draft'}
      >
        <div className="space-y-4">
          <p className="text-sm text-text-secondary">
            {transitionTarget === 'posted'
              ? `Posting ${exp.transaction_reference} (${formatINR(exp.amount)}) makes this record immutable in place and adds it to recognized grant expenditure.`
              : `Marking ${exp.transaction_reference} as void preserves the audit record while permanently excluding it from posting or recognized spend.`}
          </p>
          <div className="flex justify-end gap-2">
            <Button
              variant="secondary"
              disabled={transitioning}
              onClick={() => setTransitionTarget(null)}
            >
              Cancel
            </Button>
            <Button
              variant={transitionTarget === 'posted' ? 'primary' : 'destructive'}
              isLoading={transitioning}
              loadingText="Updating..."
              onClick={() => void handleTransition()}
            >
              {transitionTarget === 'posted' ? 'Confirm Post' : 'Confirm Void'}
            </Button>
          </div>
        </div>
      </Modal>

      {/* Modal: Dedicated Historical Correction Workflow */}
      <Modal
        isOpen={showCorrectModal}
        onClose={() => {
          if (!correcting) {
            setShowCorrectModal(false)
            setConfirmStep(false)
          }
        }}
        title="Historical Expenditure Correction"
        description="Creates a replacement posted expenditure referencing this original record, marks the original as Superseded, and retains original amounts and evidence."
        maxWidthClass="max-w-3xl"
      >
        <form onSubmit={handleCorrectionSubmit} className="space-y-4">
          {correctError && <Alert variant="danger" message={correctError} />}

          <div className="p-3 rounded-lg bg-surface-subtle border border-border-default text-xs space-y-1">
            <p className="font-semibold text-text-primary uppercase">Original Posted Entry (Preserved)</p>
            <p className="text-text-secondary">
              Ref: <strong>{exp.transaction_reference}</strong> · Invoice:{' '}
              <strong>{exp.invoice_reference || 'None'}</strong> · Amount:{' '}
              <strong>{formatINR(exp.amount)}</strong> · Category: <strong>{exp.category}</strong> ·{' '}
              Attached Evidence: <strong>{detail.linked_evidence.length} file(s)</strong>
            </p>
          </div>

          {!confirmStep ? (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
              <Select
                id="corr-grant"
                label="Grant"
                value={corrForm.grant_id}
                onChange={(e) => setCorrForm({ ...corrForm, grant_id: e.target.value })}
              >
                {grants.map((g) => (
                  <option key={g.id} value={g.id}>
                    {g.grant_name}
                  </option>
                ))}
              </Select>
              <Select
                id="corr-project"
                label="Project"
                value={corrForm.project_id}
                onChange={(e) => setCorrForm({ ...corrForm, project_id: e.target.value })}
              >
                {projects.map((p) => (
                  <option key={p.id} value={p.id}>
                    {p.name}
                  </option>
                ))}
              </Select>
              <Input
                id="corr-txn"
                label="Replacement Transaction Reference"
                required
                value={corrForm.transaction_reference}
                onChange={(e) =>
                  setCorrForm({ ...corrForm, transaction_reference: e.target.value })
                }
              />
              <Input
                id="corr-inv"
                label="Invoice Reference"
                value={corrForm.invoice_reference}
                onChange={(e) => setCorrForm({ ...corrForm, invoice_reference: e.target.value })}
              />
              <Input
                id="corr-date"
                label="Expense Date"
                type="date"
                required
                value={corrForm.expense_date}
                onChange={(e) => setCorrForm({ ...corrForm, expense_date: e.target.value })}
              />
              <Input
                id="corr-amount"
                label="Corrected Amount (INR)"
                required
                currencyPrefix
                value={corrForm.amount}
                onChange={(e) => setCorrForm({ ...corrForm, amount: e.target.value })}
              />
              <div className="md:col-span-2">
                <Input
                  id="corr-cat"
                  label="Category"
                  required
                  value={corrForm.category}
                  onChange={(e) => setCorrForm({ ...corrForm, category: e.target.value })}
                />
              </div>
              <div className="md:col-span-2">
                <Textarea
                  id="corr-desc"
                  label="Replacement Description"
                  required
                  value={corrForm.description}
                  onChange={(e) => setCorrForm({ ...corrForm, description: e.target.value })}
                />
              </div>
              <div className="md:col-span-2">
                <Textarea
                  id="corr-reason"
                  label="Correction Rationale"
                  required
                  placeholder="Explain why the original posted entry is being superseded (recorded permanently in audit log)..."
                  value={corrForm.correction_reason}
                  onChange={(e) => setCorrForm({ ...corrForm, correction_reason: e.target.value })}
                />
              </div>
              <div className="md:col-span-2">
                <label className="inline-flex items-center gap-2 text-sm text-text-primary">
                  <input
                    type="checkbox"
                    checked={corrForm.carry_forward_evidence}
                    onChange={(e) =>
                      setCorrForm({ ...corrForm, carry_forward_evidence: e.target.checked })
                    }
                  />
                  <span>
                    Carry forward existing evidence links to replacement (original evidence always
                    remains attached to superseded record)
                  </span>
                </label>
              </div>
            </div>
          ) : (
            <div className="p-4 rounded-lg border border-warning/40 bg-amber-50/40 space-y-2 text-sm">
              <p className="font-semibold text-text-primary">
                Confirm Atomic Historical Replacement
              </p>
              <p>
                Original <strong>{exp.transaction_reference}</strong> ({formatINR(exp.amount)}) will
                be marked <strong>SUPERSEDED</strong> and replaced by{' '}
                <strong>{corrForm.transaction_reference}</strong> ({formatINR(corrForm.amount)}).
              </p>
              <p className="text-xs text-text-secondary">
                Rationale: &ldquo;{corrForm.correction_reason}&rdquo;
              </p>
            </div>
          )}

          <div className="flex justify-end gap-2 pt-2">
            {confirmStep ? (
              <Button variant="secondary" disabled={correcting} onClick={() => setConfirmStep(false)}>
                ← Review Values
              </Button>
            ) : (
              <Button variant="secondary" onClick={() => setShowCorrectModal(false)}>
                Cancel
              </Button>
            )}
            <Button
              type="submit"
              variant="primary"
              isLoading={correcting}
              loadingText="Submitting Correction..."
            >
              {confirmStep ? 'Confirm & Post Correction' : 'Review & Confirm →'}
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
