import { PageHeader } from '@/components/PageHeader'
import { useEffect, useState, type FormEvent } from 'react'
import { aiOpsApi, type AiOpsOverviewDto, type RegisteredModelDto } from '@/lib/api'
import { Alert } from '@/components/Alert'
import { Badge } from '@/components/Badge'
import { Button } from '@/components/Button'
import { Card } from '@/components/Card'
import { ErrorPanel } from '@/components/ErrorPanel'
import { Input } from '@/components/FormField'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import { Modal } from '@/components/Modal'

export function AiOperationsPage() {
  const [overview, setOverview] = useState<AiOpsOverviewDto | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [actionMsg, setActionMsg] = useState<string | null>(null)
  const [verifyingKey, setVerifyingKey] = useState<string | null>(null)

  const [rollbackTarget, setRollbackTarget] = useState<RegisteredModelDto | null>(null)
  const [rollbackToVersion, setRollbackToVersion] = useState('')
  const [rollbackReason, setRollbackReason] = useState('')
  const [rollingBack, setRollingBack] = useState(false)

  async function loadOverview() {
    setLoading(true)
    setError(null)
    try {
      const res = await aiOpsApi.getOverview()
      setOverview(res.data)
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(msg || 'Unable to load AI Operations & Governance status.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadOverview()
  }, [])

  async function handleVerify(model: RegisteredModelDto) {
    const k = `${model.model_id}:${model.version}`
    setVerifyingKey(k)
    setActionMsg(null)
    setError(null)
    try {
      const res = await aiOpsApi.verifyModel(model.model_id, model.version)
      const valid = Boolean(res.data?.valid)
      setActionMsg(
        `Integrity check for ${model.model_id} v${model.version}: ${valid ? 'PASSED (SHA-256 verified)' : 'FAILED'}`
      )
      await loadOverview()
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(msg || 'Artifact verification failed.')
    } finally {
      setVerifyingKey(null)
    }
  }

  async function handleRollbackSubmit(e: FormEvent) {
    e.preventDefault()
    if (!rollbackTarget) return
    setRollingBack(true)
    setError(null)
    setActionMsg(null)
    try {
      await aiOpsApi.rollbackModel(rollbackTarget.model_id, {
        from_version: rollbackTarget.version,
        to_version: rollbackToVersion.trim(),
        reason: rollbackReason.trim(),
      })
      setActionMsg(
        `Rolled back ${rollbackTarget.model_id} from v${rollbackTarget.version} to v${rollbackToVersion.trim()}.`
      )
      setRollbackTarget(null)
      setRollbackToVersion('')
      setRollbackReason('')
      await loadOverview()
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(msg || 'Rollback request rejected.')
    } finally {
      setRollingBack(false)
    }
  }

  if (loading && !overview) {
    return (
      <div className="page-layout space-y-4">
        <LoadingSkeleton className="h-10 w-80" />
        <LoadingSkeleton className="h-44" />
        <LoadingSkeleton className="h-64" />
      </div>
    )
  }

  if (error && !overview) {
    return (
      <div className="page-layout space-y-3">
        <ErrorPanel message={error} />
        <Button size="sm" variant="secondary" onClick={() => void loadOverview()}>
          Retry
        </Button>
      </div>
    )
  }

  if (!overview) return null

  const latencyEntries = Object.entries(overview.telemetry.latency_summary_ms)

  return (
    <div className="page-layout space-y-6">
      <PageHeader className="flex flex-wrap items-start justify-between gap-4 border-b border-border-default pb-4">
        <div>
          <h1 className="text-h1 font-semibold text-text-primary">
            AI Operations &amp; Governance
          </h1>
          <p className="text-sm text-text-secondary mt-1">
            Centralized capability policy, artifact integrity, operational telemetry, and staging rollback controls. No private NGO financial ledger access.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <Badge label={`Env: ${overview.environment}`} variant="info" />
          <Badge label={`Production AI: ${overview.production_ai_verdict}`} variant="danger" />
          <Badge
            label={`Registry: ${overview.registry_persistence}`}
            variant={overview.registry_persistence === 'postgresql' ? 'success' : 'warning'}
          />
          <Button size="sm" variant="secondary" onClick={() => void loadOverview()}>
            Refresh
          </Button>
        </div>
      </PageHeader>

      {error && <Alert variant="danger" message={error} onDismiss={() => setError(null)} />}
      {actionMsg && <Alert variant="info" message={actionMsg} onDismiss={() => setActionMsg(null)} />}

      {/* Safety Posture & Pending Governance */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Card title="Safety Posture &amp; Provider Controls" subtitle="Fail-closed defaults enforced server-side">
          <dl className="grid grid-cols-2 gap-3 text-xs">
            <div className="p-2.5 rounded border border-border-default bg-surface-subtle/40">
              <dt className="text-text-muted">AI_PROVIDER</dt>
              <dd className="font-semibold text-text-primary mt-0.5">
                {overview.safety_posture.ai_provider}
              </dd>
            </div>
            <div className="p-2.5 rounded border border-border-default bg-surface-subtle/40">
              <dt className="text-text-muted">Private Object Storage</dt>
              <dd className="font-semibold text-text-primary mt-0.5">
                {overview.storage_healthy ? 'Healthy' : 'Unavailable'}
              </dd>
            </div>
            <div className="p-2.5 rounded border border-border-default bg-surface-subtle/40">
              <dt className="text-text-muted">Auto Retrain / Auto Promote</dt>
              <dd className="font-semibold text-text-primary mt-0.5">
                {String(overview.safety_posture.auto_retrain_enabled)} /{' '}
                {String(overview.safety_posture.auto_promote_enabled)}
              </dd>
            </div>
            <div className="p-2.5 rounded border border-border-default bg-surface-subtle/40">
              <dt className="text-text-muted">Prometheus Exporter</dt>
              <dd className="font-semibold text-text-primary mt-0.5">
                {overview.telemetry.prometheus_enabled ? 'Enabled (Bounded Labels)' : 'Unavailable'}
              </dd>
            </div>
          </dl>

          {overview.provider_readiness && (
            <div className="mt-4 pt-3 border-t border-border-default space-y-2 text-xs">
              <p className="font-semibold text-text-secondary">Optional LLM Provider Configuration Status</p>
              {Object.entries(overview.provider_readiness).map(([name, info]) => (
                <div
                  key={name}
                  className="p-2 rounded border border-border-default flex flex-wrap items-center justify-between gap-2"
                >
                  <div>
                    <span className="font-medium text-text-primary uppercase">{name}</span>
                    <span className="text-text-muted ml-2">
                      ({info.privacy_classification} · {info.reason})
                    </span>
                    {info.missing_fields.length > 0 && (
                      <p className="text-[11px] text-text-secondary mt-0.5">
                        Required: {info.missing_fields.join(', ')}
                      </p>
                    )}
                  </div>
                  <Badge
                    label={info.ready ? 'READY' : info.status.toUpperCase()}
                    variant={info.ready ? 'success' : 'warning'}
                  />
                </div>
              ))}
            </div>
          )}
        </Card>

        <Card
          title="Pending Governance Decisions (D-17 to D-22)"
          subtitle="Production activation stays disabled until formal PO/Governance sign-off"
        >
          <ul className="space-y-1.5 text-xs">
            {overview.pending_governance_decisions.map((d) => (
              <li
                key={d.id}
                className="flex items-center justify-between gap-2 border-b border-border-default/60 pb-1"
              >
                <span>
                  <strong className="text-text-primary">{d.id}:</strong>{' '}
                  <span className="text-text-secondary">{d.description}</span>
                </span>
                <Badge label={d.status} variant="warning" />
              </li>
            ))}
          </ul>
        </Card>
      </div>

      {/* Capability Policy Matrix */}
      <Card
        title="AI Capability Policy Matrix"
        subtitle="Evaluated fail-closed per capability, environment, governance gate, and artifact integrity"
      >
        <div className="overflow-x-auto">
          <table className="w-full text-xs border-collapse">
            <thead>
              <tr className="border-b border-border-default text-left text-text-secondary">
                <th className="py-2 pr-3">Capability</th>
                <th className="py-2 pr-3">State</th>
                <th className="py-2 pr-3">Artifact Check</th>
                <th className="py-2 pr-3">Governance Blockers</th>
                <th className="py-2">Policy Reason</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border-default">
              {overview.capabilities.map((cap) => (
                <tr key={cap.capability}>
                  <td className="py-2 pr-3 font-mono font-medium text-text-primary">
                    {cap.capability}
                  </td>
                  <td className="py-2 pr-3">
                    <Badge
                      label={cap.allowed ? cap.mode.toUpperCase() : cap.mode.toUpperCase()}
                      variant={cap.allowed ? 'success' : cap.mode === 'blocked_governance' ? 'warning' : 'danger'}
                    />
                  </td>
                  <td className="py-2 pr-3">
                    {cap.artifact_integrity_ok == null
                      ? 'N/A'
                      : cap.artifact_integrity_ok
                      ? 'Verified'
                      : 'Failed'}
                  </td>
                  <td className="py-2 pr-3">
                    {cap.pending_decisions.length > 0 ? cap.pending_decisions.join(', ') : 'None'}
                  </td>
                  <td className="py-2 text-text-secondary">{cap.reason}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Registered Models */}
      <Card
        title="Registered Models &amp; Pipeline Artifacts"
        subtitle="Backed by transactional registry metadata; production activation button deliberately omitted"
      >
        <div className="overflow-x-auto">
          <table className="w-full text-xs border-collapse">
            <thead>
              <tr className="border-b border-border-default text-left text-text-secondary">
                <th className="py-2 pr-3">Model / Pipeline</th>
                <th className="py-2 pr-3">Version</th>
                <th className="py-2 pr-3">Lifecycle State</th>
                <th className="py-2 pr-3">Integrity Status</th>
                <th className="py-2 pr-3">Prod Eligible</th>
                <th className="py-2">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-border-default">
              {overview.models.map((m) => (
                <tr key={`${m.model_id}:${m.version}`}>
                  <td className="py-2 pr-3">
                    <p className="font-semibold text-text-primary">{m.model_id}</p>
                    <p className="text-[11px] text-text-muted">{m.framework}</p>
                  </td>
                  <td className="py-2 pr-3 font-mono">{m.version}</td>
                  <td className="py-2 pr-3">
                    <Badge
                      label={m.lifecycle_state}
                      variant={
                        m.lifecycle_state === 'REVOKED'
                          ? 'danger'
                          : m.lifecycle_state === 'STAGING_APPROVED'
                          ? 'info'
                          : 'default'
                      }
                    />
                  </td>
                  <td className="py-2 pr-3">
                    {m.last_integrity_check?.valid ? 'Verified' : m.last_integrity_check?.reason || 'Unavailable'}
                  </td>
                  <td className="py-2 pr-3">
                    {m.production_deployment_allowed ? 'Yes' : 'NO-GO'}
                  </td>
                  <td className="py-2 flex flex-wrap gap-2">
                    <Button
                      size="sm"
                      variant="secondary"
                      disabled={verifyingKey === `${m.model_id}:${m.version}`}
                      onClick={() => void handleVerify(m)}
                    >
                      {verifyingKey === `${m.model_id}:${m.version}` ? 'Verifying...' : 'Verify SHA-256'}
                    </Button>
                    {m.lifecycle_state !== 'REVOKED' && m.lifecycle_state !== 'DEPRECATED' && (
                      <Button
                        size="sm"
                        variant="tertiary"
                        onClick={() => {
                          setRollbackTarget(m)
                          setRollbackToVersion(m.rollback_target || '')
                        }}
                      >
                        Rollback
                      </Button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {overview.anomalylab_evaluation && (
        <Card
          title={`AnomalyLab Evaluation (${overview.anomalylab_evaluation.experiment_id} · Offline Research Only)`}
          subtitle="Synthetic benchmark metrics read directly from model artifact manifest; NO online scoring API enabled (D-21 Pending)."
        >
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs">
            {overview.anomalylab_evaluation.test_metrics && (
              <div className="p-3 rounded border border-border-default bg-surface-subtle/40 space-y-1">
                <p className="font-semibold text-text-primary">Synthetic Test Split</p>
                <p className="text-text-secondary">
                  Records: {String(overview.anomalylab_evaluation.test_metrics.n_records ?? 'N/A')} · Precision:{' '}
                  {String(overview.anomalylab_evaluation.test_metrics.precision ?? 'N/A')} · Recall:{' '}
                  {String(overview.anomalylab_evaluation.test_metrics.recall ?? 'N/A')}
                </p>
                <p className="text-text-muted">
                  PR-AUC: {String(overview.anomalylab_evaluation.test_metrics.pr_auc ?? 'N/A')} · ROC-AUC:{' '}
                  {String(overview.anomalylab_evaluation.test_metrics.roc_auc ?? 'N/A')} · Schema Features:{' '}
                  {overview.anomalylab_evaluation.feature_count ?? 'N/A'}
                </p>
              </div>
            )}
            {overview.anomalylab_evaluation.time_forward_metrics && (
              <div className="p-3 rounded border border-border-default bg-surface-subtle/40 space-y-1">
                <p className="font-semibold text-text-primary">Time-Forward Evaluation Split</p>
                <p className="text-text-secondary">
                  Records: {String(overview.anomalylab_evaluation.time_forward_metrics.n_records ?? 'N/A')} · Precision:{' '}
                  {String(overview.anomalylab_evaluation.time_forward_metrics.precision ?? 'N/A')} · Recall:{' '}
                  {String(overview.anomalylab_evaluation.time_forward_metrics.recall ?? 'N/A')}
                </p>
                <p className="text-text-muted">
                  PR-AUC: {String(overview.anomalylab_evaluation.time_forward_metrics.pr_auc ?? 'N/A')} · ROC-AUC:{' '}
                  {String(overview.anomalylab_evaluation.time_forward_metrics.roc_auc ?? 'N/A')}
                </p>
              </div>
            )}
          </div>
          {overview.anomalylab_evaluation.step07_comparison &&
            overview.anomalylab_evaluation.step07_comparison.length > 0 && (
              <div className="mt-4 pt-3 border-t border-border-default overflow-x-auto">
                <p className="text-xs font-semibold text-text-secondary mb-2">
                  Step 07 Benchmark Comparison (exp_15_7_002 · Org-Separated Synthetic Test Split)
                </p>
                <table className="w-full text-xs border-collapse">
                  <thead>
                    <tr className="border-b border-border-default text-left text-text-muted">
                      <th className="py-1.5 pr-3">Model</th>
                      <th className="py-1.5 pr-3 text-right">Precision</th>
                      <th className="py-1.5 pr-3 text-right">Recall</th>
                      <th className="py-1.5 pr-3 text-right">F1</th>
                      <th className="py-1.5 pr-3 text-right">PR-AUC</th>
                      <th className="py-1.5 pr-3 text-right">ROC-AUC</th>
                      <th className="py-1.5 text-right">Legit FPR</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-border-default/60">
                    {overview.anomalylab_evaluation.step07_comparison.map((row) => (
                      <tr key={String(row.name)}>
                        <td className="py-1.5 pr-3 font-mono text-text-primary">{row.name}</td>
                        <td className="py-1.5 pr-3 text-right">{row.precision != null ? row.precision.toFixed(3) : '—'}</td>
                        <td className="py-1.5 pr-3 text-right">{row.recall != null ? row.recall.toFixed(3) : '—'}</td>
                        <td className="py-1.5 pr-3 text-right">{row.f1 != null ? row.f1.toFixed(3) : '—'}</td>
                        <td className="py-1.5 pr-3 text-right">{row.pr_auc != null ? row.pr_auc.toFixed(3) : '—'}</td>
                        <td className="py-1.5 pr-3 text-right">{row.roc_auc != null ? row.roc_auc.toFixed(3) : '—'}</td>
                        <td className="py-1.5 text-right">{row.legit_fpr != null ? row.legit_fpr.toFixed(3) : '—'}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
        </Card>
      )}

      {/* Operational Telemetry */}
      <Card
        title="Operational AI Telemetry (Runtime Process)"
        subtitle="Real in-process measurements only; unavailable/zero measurements shown explicitly"
      >
        {latencyEntries.length === 0 ? (
          <p className="text-xs text-text-muted">
            No runtime AI inference requests recorded in this server process yet.
          </p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4 text-xs">
            {latencyEntries.map(([cap, stats]) => (
              <div key={cap} className="p-3 rounded border border-border-default bg-surface-subtle/40">
                <p className="font-semibold text-text-primary uppercase">{cap}</p>
                <p className="text-text-secondary mt-1">
                  Samples: {stats.count} · p50: {stats.p50_ms} ms · p95: {stats.p95_ms} ms
                </p>
              </div>
            ))}
          </div>
        )}
      </Card>

      <Modal
        isOpen={Boolean(rollbackTarget)}
        onClose={() => setRollbackTarget(null)}
        title={`Rollback ${rollbackTarget?.model_id ?? ''}`}
        description="Execute transactional version rollback within staging/research scope. Target must be non-revoked, compatible, and SHA-256 verified."
      >
        <form onSubmit={handleRollbackSubmit} className="space-y-3">
          <Input
            id="rb-to-ver"
            label="Target Eligible Version"
            required
            value={rollbackToVersion}
            onChange={(e) => setRollbackToVersion(e.target.value)}
            placeholder="e.g. 15.5.0"
          />
          <Input
            id="rb-reason"
            label="Rollback Reason (Audit Log)"
            required
            value={rollbackReason}
            onChange={(e) => setRollbackReason(e.target.value)}
            placeholder="Describe observed issue or verification requirement"
          />
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="secondary" type="button" onClick={() => setRollbackTarget(null)}>
              Cancel
            </Button>
            <Button variant="destructive" type="submit" isLoading={rollingBack}>
              Execute Rollback
            </Button>
          </div>
        </form>
      </Modal>
    </div>
  )
}
