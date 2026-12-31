import { useEffect, useState, type FormEvent } from 'react'
import {
  integrationsApi,
  type ExternalObservationDto,
  type IntegrationProviderDto,
  type OrgExternalReferenceDto,
} from '@/lib/api'
import { formatINR } from '@/lib/permissions'
import { Alert } from '@/components/Alert'
import { Badge } from '@/components/Badge'
import { Button } from '@/components/Button'
import { Card } from '@/components/Card'
import { Input, Select, Textarea } from '@/components/FormField'
import { Modal } from '@/components/Modal'
import { SourceBadge } from '@/components/SourceBadge'

interface ExternalIntegrationPanelProps {
  orgId: string
  canRegisterRef: boolean
  canTriggerSync: boolean
  onSyncCompleted?: () => void
}

export function ExternalIntegrationPanel({
  orgId,
  canRegisterRef,
  canTriggerSync,
  onSyncCompleted,
}: ExternalIntegrationPanelProps) {
  const [providers, setProviders] = useState<IntegrationProviderDto[]>([])
  const [refs, setRefs] = useState<OrgExternalReferenceDto[]>([])
  const [observations, setObservations] = useState<ExternalObservationDto[]>([])
  const [loading, setLoading] = useState(true)
  const [panelError, setPanelError] = useState<string | null>(null)
  const [panelMsg, setPanelMsg] = useState<string | null>(null)

  const [showRefModal, setShowRefModal] = useState(false)
  const [refProvider, setRefProvider] = useState('ngo_darpan')
  const [refIdentifier, setRefIdentifier] = useState('')
  const [refEntityName, setRefEntityName] = useState('')
  const [refGrantConsent, setRefGrantConsent] = useState(false)
  const [savingRef, setSavingRef] = useState(false)

  const [syncProvider, setSyncProvider] = useState('synthetic_gov_sandbox')
  const [syncOp, setSyncOp] = useState<
    'verify_org' | 'fetch_grants' | 'fetch_financial_observations' | 'fetch_document'
  >('fetch_financial_observations')
  const [syncing, setSyncing] = useState(false)

  const [reviewTarget, setReviewTarget] = useState<ExternalObservationDto | null>(null)
  const [reviewStatus, setReviewStatus] = useState<'acknowledged' | 'disputed' | 'reconciled'>('acknowledged')
  const [reviewNotes, setReviewNotes] = useState('')
  const [savingReview, setSavingReview] = useState(false)

  async function loadAll() {
    if (!orgId) return
    setLoading(true)
    setPanelError(null)
    try {
      const [provRes, refRes, obsRes] = await Promise.all([
        integrationsApi.listOrgProviders(orgId),
        integrationsApi.listOrgReferences(orgId),
        integrationsApi.listOrgObservations(orgId, { page_size: 20 }),
      ])
      setProviders(provRes.data)
      setRefs(refRes.data)
      setObservations(obsRes.data)
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setPanelError(msg || 'Unable to load external source integration status.')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    void loadAll()
  }, [orgId])

  async function handleRegisterRef(e: FormEvent) {
    e.preventDefault()
    setSavingRef(true)
    setPanelError(null)
    setPanelMsg(null)
    try {
      await integrationsApi.createOrgReference(orgId, {
        provider_key: refProvider,
        external_identifier: refIdentifier.trim(),
        external_entity_name: refEntityName.trim() || undefined,
        grant_consent: refGrantConsent,
      })
      setShowRefModal(false)
      setRefIdentifier('')
      setRefEntityName('')
      setRefGrantConsent(false)
      setPanelMsg('External source identifier registered as NGO_SUBMITTED provenance.')
      await loadAll()
      onSyncCompleted?.()
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setPanelError(msg || 'Failed to register external reference.')
    } finally {
      setSavingRef(false)
    }
  }

  async function handleConsentToggle(ref: OrgExternalReferenceDto) {
    setPanelError(null)
    setPanelMsg(null)
    const next = ref.consent_status === 'consented' ? 'revoked' : 'consented'
    try {
      await integrationsApi.updateOrgConsent(orgId, ref.id, next)
      setPanelMsg(`External data access consent updated to '${next}'.`)
      await loadAll()
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setPanelError(msg || 'Failed to update consent state.')
    }
  }

  async function handleSync(e: FormEvent) {
    e.preventDefault()
    setSyncing(true)
    setPanelError(null)
    setPanelMsg(null)
    try {
      const runRes = await integrationsApi.triggerOrgSync(orgId, {
        provider_key: syncProvider,
        operation: syncOp,
        idempotency_key: `ui-sync-${orgId.slice(0, 8)}-${syncProvider}-${syncOp}-${Date.now()}`,
      })
      const run = runRes.data
      setPanelMsg(
        `Sync ${run.status} (${run.provider_key} · ${run.operation}): persisted ${run.records_persisted} observation(s), discrepancies flagged: ${run.discrepancies_detected}.`
      )
      await loadAll()
      onSyncCompleted?.()
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setPanelError(msg || 'External sync blocked or failed.')
    } finally {
      setSyncing(false)
    }
  }

  async function handleReviewSubmit(e: FormEvent) {
    e.preventDefault()
    if (!reviewTarget) return
    setSavingReview(true)
    setPanelError(null)
    setPanelMsg(null)
    try {
      await integrationsApi.reviewObservation(orgId, reviewTarget.id, {
        human_review_status: reviewStatus,
        review_notes: reviewNotes.trim(),
      })
      setReviewTarget(null)
      setReviewNotes('')
      setPanelMsg('Human verification decision recorded on external observation.')
      await loadAll()
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setPanelError(msg || 'Failed to record observation review.')
    } finally {
      setSavingReview(false)
    }
  }

  return (
    <Card
      title="External Portal Verification & Financial Comparison"
      subtitle="Policy-gated external references and read-only financial comparisons. External data never overwrites internal NGO grants, receipts, or expenditures automatically."
      headerAction={
        canRegisterRef ? (
          <Button variant="secondary" onClick={() => setShowRefModal(true)}>
            + Register External ID
          </Button>
        ) : undefined
      }
    >
      <div className="space-y-5">
        {panelError && <Alert variant="danger" message={panelError} />}
        {panelMsg && <Alert variant="info" message={panelMsg} />}

        {/* Registered References */}
        <div>
          <h3 className="text-sm font-semibold text-text-primary mb-2">
            Registered External Portal Identifiers
          </h3>
          {loading ? (
            <p className="text-xs text-text-muted">Loading external references...</p>
          ) : refs.length === 0 ? (
            <p className="text-xs text-text-muted">
              No external portal IDs (e.g., NGO DARPAN Unique ID, FCRA Registration, Synthetic Sandbox)
              registered yet.
            </p>
          ) : (
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
              {refs.map((r) => (
                <div key={r.id} className="p-3 rounded-lg border border-border-default bg-surface-subtle/30 text-xs space-y-1">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-text-primary">
                      {r.provider_key} · {r.external_identifier}
                    </span>
                    <Badge
                      label={r.match_confidence_status}
                      variant={r.match_confidence_status === 'exact_id_match' ? 'success' : 'warning'}
                    />
                  </div>
                  {r.external_entity_name && (
                    <p className="text-text-secondary">Observed entity: {r.external_entity_name}</p>
                  )}
                  <p className="text-text-muted">
                    Consent: <strong>{r.consent_status}</strong> · Authorization: {r.authorization_status}
                  </p>
                  {r.format_advisory && <p className="text-warning">{r.format_advisory}</p>}
                  {canRegisterRef && (
                    <div className="pt-1">
                      <Button variant="secondary" onClick={() => void handleConsentToggle(r)}>
                        {r.consent_status === 'consented' ? 'Revoke Consent' : 'Grant Consent'}
                      </Button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Policy-Checked Sync Trigger */}
        {canTriggerSync && providers.length > 0 && (
          <form onSubmit={handleSync} className="p-3 rounded-lg border border-border-default bg-surface-subtle/20 flex flex-wrap items-end gap-3">
            <div className="min-w-[220px] flex-1">
              <Select
                id="ext-sync-provider"
                label="Integration Provider"
                value={syncProvider}
                onChange={(e) => setSyncProvider(e.target.value)}
              >
                {providers.map((p) => (
                  <option key={p.provider_key} value={p.provider_key}>
                    {p.display_name} [{p.discovery_classification}]
                  </option>
                ))}
              </Select>
            </div>
            <div className="min-w-[200px] flex-1">
              <Select
                id="ext-sync-op"
                label="Operation"
                value={syncOp}
                onChange={(e) => setSyncOp(e.target.value as typeof syncOp)}
              >
                <option value="verify_org">Verify Organization Profile</option>
                <option value="fetch_grants">Fetch Grant Sanctions</option>
                <option value="fetch_financial_observations">Fetch Financial Observations</option>
                <option value="fetch_document">Fetch Document Notice</option>
              </Select>
            </div>
            <Button type="submit" variant="primary" isLoading={syncing} loadingText="Syncing...">
              Run Policy-Checked Sync
            </Button>
          </form>
        )}

        {/* Observations & Financial Comparison */}
        <div>
          <h3 className="text-sm font-semibold text-text-primary mb-2">
            External Observations &amp; Ledger Comparison
          </h3>
          {observations.length === 0 ? (
            <p className="text-xs text-text-muted">
              No automated API observations persisted for this organization yet.
            </p>
          ) : (
            <div className="space-y-2.5">
              {observations.map((obs) => (
                <div key={obs.id} className="p-3 rounded-lg border border-border-default bg-surface-card text-xs space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-text-primary">
                        {obs.provider_key} · {obs.external_record_id}
                      </span>
                      <SourceBadge status={obs.source_status} />
                      <Badge
                        label={obs.reconciliation_status}
                        variant={
                          obs.reconciliation_status === 'matched'
                            ? 'success'
                            : obs.reconciliation_status === 'informational_only'
                            ? 'info'
                            : 'warning'
                        }
                      />
                      {obs.is_synthetic && <Badge label="SYNTHETIC DATA" variant="info" />}
                      {obs.superseded_by_id && <Badge label="Superseded" variant="default" />}
                    </div>
                    <Badge label={`Review: ${obs.human_review_status}`} variant="default" />
                  </div>

                  {(obs.observed_amount_inr || obs.internal_amount_inr) && (
                    <div className="grid grid-cols-1 sm:grid-cols-3 gap-2 p-2 rounded bg-surface-subtle/40">
                      <div>
                        <span className="text-text-muted">External Observed: </span>
                        <strong>{formatINR(obs.observed_amount_inr)}</strong>
                      </div>
                      <div>
                        <span className="text-text-muted">Internal Ledger: </span>
                        <strong>{formatINR(obs.internal_amount_inr)}</strong>
                      </div>
                      <div>
                        <span className="text-text-muted">Variance: </span>
                        <strong>{formatINR(obs.variance_amount_inr)}</strong>
                      </div>
                    </div>
                  )}

                  {typeof obs.safe_summary?.discrepancy_note === 'string' && (
                    <p className="text-text-secondary">{obs.safe_summary.discrepancy_note}</p>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-2 text-text-muted">
                    <span>
                      Observed: {new Date(obs.external_observed_at).toLocaleString('en-IN')} · Payload
                      SHA-256: <code>{obs.payload_sha256.slice(0, 12)}…</code>
                    </span>
                    {canTriggerSync && (
                      <Button
                        variant="secondary"
                        onClick={() => {
                          setReviewTarget(obs)
                          setReviewStatus('acknowledged')
                          setReviewNotes(obs.review_notes ?? '')
                        }}
                      >
                        Record Human Verification
                      </Button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Register Reference Modal */}
      <Modal
        isOpen={showRefModal}
        onClose={() => setShowRefModal(false)}
        title="Register External Portal Reference"
        description="Links an external identifier (e.g., NGO DARPAN ID) as NGO_SUBMITTED provenance."
      >
        <form onSubmit={handleRegisterRef} className="space-y-4">
          <Select
            id="ref-provider"
            label="Provider"
            value={refProvider}
            onChange={(e) => setRefProvider(e.target.value)}
          >
            {providers.map((p) => (
              <option key={p.provider_key} value={p.provider_key}>
                {p.display_name} ({p.discovery_classification})
              </option>
            ))}
          </Select>
          <Input
            id="ref-id"
            label="External Identifier"
            required
            placeholder="e.g., MH/2026/0012345"
            value={refIdentifier}
            onChange={(e) => setRefIdentifier(e.target.value)}
          />
          <Input
            id="ref-name"
            label="Entity Name on External Portal (optional)"
            value={refEntityName}
            onChange={(e) => setRefEntityName(e.target.value)}
          />
          <label className="flex items-center gap-2 text-xs text-text-secondary">
            <input
              type="checkbox"
              checked={refGrantConsent}
              onChange={(e) => setRefGrantConsent(e.target.checked)}
            />
            Organization explicitly grants consent for read-only integration sync where authorized.
          </label>
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setShowRefModal(false)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" isLoading={savingRef} loadingText="Saving...">
              Register Reference
            </Button>
          </div>
        </form>
      </Modal>

      {/* Human Observation Review Modal */}
      <Modal
        isOpen={reviewTarget !== null}
        onClose={() => setReviewTarget(null)}
        title="Record Human Review of External Observation"
        description="Human sign-off documents review status without automatically changing internal financial records."
      >
        <form onSubmit={handleReviewSubmit} className="space-y-4">
          <Select
            id="obs-review-status"
            label="Review Disposition"
            value={reviewStatus}
            onChange={(e) => setReviewStatus(e.target.value as typeof reviewStatus)}
          >
            <option value="acknowledged">Acknowledged (Variance noted)</option>
            <option value="disputed">Disputed (External source differs from records)</option>
            <option value="reconciled">Reconciled (Verified against internal ledger)</option>
          </Select>
          <Textarea
            id="obs-review-notes"
            label="Verification Rationale (Mandatory)"
            required
            value={reviewNotes}
            onChange={(e) => setReviewNotes(e.target.value)}
          />
          <div className="flex justify-end gap-2">
            <Button variant="secondary" onClick={() => setReviewTarget(null)}>
              Cancel
            </Button>
            <Button type="submit" variant="primary" isLoading={savingReview} loadingText="Saving...">
              Save Verification Decision
            </Button>
          </div>
        </form>
      </Modal>
    </Card>
  )
}
