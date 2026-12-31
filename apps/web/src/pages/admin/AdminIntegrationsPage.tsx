import { PageHeader } from '@/components/PageHeader'
import { useEffect, useState, type FormEvent } from 'react'
import {
  dataSourcesApi,
  ingestionApi,
  integrationsApi,
  type AdminIntegrationsOverviewDto,
  type DataSourceDto,
  type IntegrationProviderDto,
  type UniversalIngestionBatchDto,
} from '@/lib/api'
import { Alert } from '@/components/Alert'
import { Badge } from '@/components/Badge'
import { Button } from '@/components/Button'
import { Card } from '@/components/Card'
import { ErrorPanel } from '@/components/ErrorPanel'
import { Input, Select } from '@/components/FormField'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'

type Step08ConnectorStatus =
  | 'CONNECTED'
  | 'AVAILABLE'
  | 'API_KEY_REQUIRED'
  | 'APPROVAL_REQUIRED'
  | 'MANUAL_IMPORT_ONLY'
  | 'UNAVAILABLE'
  | 'ERROR'

function mapProviderConnectorStatus(p: IntegrationProviderDto): Step08ConnectorStatus {
  if (p.circuit_state === 'open' || p.last_health_status === 'unhealthy') return 'ERROR'
  if (p.is_enabled && p.last_health_status === 'healthy') return 'CONNECTED'
  if (p.discovery_classification === 'NO_PUBLIC_API') return 'MANUAL_IMPORT_ONLY'
  if (p.discovery_classification === 'REQUIREMENT_NOT_APPROVED') return 'APPROVAL_REQUIRED'
  if (p.auth_type && /api.?key|oauth|client.?secret|token/i.test(p.auth_type)) return 'API_KEY_REQUIRED'
  if (p.discovery_classification === 'LOCAL_DEV_ENABLED' || p.discovery_classification === 'SYNTHETIC_CONTRACT_ONLY') {
    return 'AVAILABLE'
  }
  return 'APPROVAL_REQUIRED'
}

function mapDataSourceStatus(ds: DataSourceDto): Step08ConnectorStatus {
  if (ds.status === 'PUBLIC_API_ACCESSIBLE' || ds.status === 'PUBLIC_DATA_AVAILABLE') return 'AVAILABLE'
  if (ds.status === 'API_KEY_REQUIRED') return 'API_KEY_REQUIRED'
  if (ds.status === 'CAPTCHA_PROTECTED' || ds.status === 'MANUAL_ONLY' || ds.status === 'NO_PUBLIC_API') return 'MANUAL_IMPORT_ONLY'
  if (ds.status === 'AUTH_REQUIRED' || ds.status === 'APPROVAL_REQUIRED' || ds.status === 'GOVERNMENT_APPROVAL_REQUIRED' || ds.status === 'ACCESS_PENDING') return 'APPROVAL_REQUIRED'
  if (ds.status === 'ERROR') return 'ERROR'
  return 'UNAVAILABLE'
}

function step08StatusVariant(status: Step08ConnectorStatus): 'default' | 'info' | 'warning' | 'danger' | 'success' {
  switch (status) {
    case 'CONNECTED':
    case 'AVAILABLE':
      return 'success'
    case 'API_KEY_REQUIRED':
    case 'APPROVAL_REQUIRED':
      return 'warning'
    case 'ERROR':
      return 'danger'
    case 'MANUAL_IMPORT_ONLY':
      return 'info'
    default:
      return 'default'
  }
}

function classificationVariant(classification: string): 'default' | 'info' | 'warning' | 'danger' | 'success' {
  if (classification === 'SYNTHETIC_CONTRACT_ONLY' || classification === 'LOCAL_DEV_ENABLED') {
    return 'info'
  }
  if (classification === 'NO_PUBLIC_API' || classification === 'REQUIREMENT_NOT_APPROVED') {
    return 'default'
  }
  return 'warning'
}

export function AdminIntegrationsPage() {
  const [overview, setOverview] = useState<AdminIntegrationsOverviewDto | null>(null)
  const [dataSources, setDataSources] = useState<DataSourceDto[]>([])
  const [ingestBatches, setIngestBatches] = useState<UniversalIngestionBatchDto[]>([])
  const [syncingKey, setSyncingKey] = useState<string | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)
  const [actionMsg, setActionMsg] = useState<string | null>(null)
  const [busyKey, setBusyKey] = useState<string | null>(null)

  const [notifChannel, setNotifChannel] = useState<'email' | 'sms'>('email')
  const [notifRecipient, setNotifRecipient] = useState('reviewer@audit.gov.in')
  const [notifSubject, setNotifSubject] = useState('Integration Governance Health Notice')
  const [sendingNotif, setSendingNotif] = useState(false)
  const [retryingNotifId, setRetryingNotifId] = useState<string | null>(null)

  async function loadOverview() {
    setLoading(true)
    setError(null)
    try {
      const res = await integrationsApi.getAdminOverview()
      setOverview(res.data)
      void Promise.all([
        dataSourcesApi.list().catch(() => ({ data: [] as DataSourceDto[] })),
        ingestionApi.listAdminBatches(10).catch(() => ({ data: [] as UniversalIngestionBatchDto[] })),
      ]).then(([dsRes, batchRes]) => {
        setDataSources(dsRes.data)
        setIngestBatches(batchRes.data)
      })
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(msg || 'Unable to load External Integrations Operations & Governance state.')
    } finally {
      setLoading(false)
    }
  }

  async function handleSyncPublicSource(sourceKey: 'world_bank_india' | 'iati_public_xml' | 'un_sdg_india') {
    setSyncingKey(sourceKey)
    setError(null)
    setActionMsg(null)
    try {
      const res = await ingestionApi.syncAdminPublicSource(sourceKey, 100)
      setActionMsg(
        `Public source sync (${sourceKey}): ${res.data.status} — ${res.data.valid_records} observations staged for review, ${res.data.duplicate_records} duplicates skipped.`
      )
      await loadOverview()
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(msg || `Public source sync failed for ${sourceKey}.`)
    } finally {
      setSyncingKey(null)
    }
  }

  async function handleRetryNotification(notificationId: string) {
    setRetryingNotifId(notificationId)
    setError(null)
    setActionMsg(null)
    try {
      const res = await integrationsApi.retryAdminNotification(notificationId)
      setActionMsg(`Outbox retry result: ${res.data.status} (attempts: ${res.data.attempts}).`)
      await loadOverview()
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(msg || 'Notification retry failed.')
    } finally {
      setRetryingNotifId(null)
    }
  }

  useEffect(() => {
    void loadOverview()
  }, [])

  async function handleHealthCheck(provider: IntegrationProviderDto) {
    setBusyKey(provider.provider_key)
    setError(null)
    setActionMsg(null)
    try {
      const res = await integrationsApi.checkAdminProviderHealth(provider.provider_key)
      setActionMsg(
        `Health check for ${provider.display_name}: ${res.data.healthy ? 'HEALTHY' : 'UNHEALTHY'} (${res.data.detail})`
      )
      await loadOverview()
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(msg || `Health check blocked for ${provider.display_name}.`)
    } finally {
      setBusyKey(null)
    }
  }

  async function handleResetCircuit(provider: IntegrationProviderDto) {
    setBusyKey(provider.provider_key)
    setError(null)
    setActionMsg(null)
    try {
      await integrationsApi.updateAdminProvider(provider.provider_key, { reset_circuit: true })
      setActionMsg(`Circuit breaker reset for ${provider.display_name}.`)
      await loadOverview()
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(msg || `Unable to reset circuit for ${provider.display_name}.`)
    } finally {
      setBusyKey(null)
    }
  }

  async function handleToggleSynthetic(provider: IntegrationProviderDto) {
    setBusyKey(provider.provider_key)
    setError(null)
    setActionMsg(null)
    try {
      await integrationsApi.updateAdminProvider(provider.provider_key, { is_enabled: !provider.is_enabled })
      setActionMsg(
        `${provider.display_name} ${!provider.is_enabled ? 'enabled' : 'disabled'} cleanly.`
      )
      await loadOverview()
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(msg || `Governance policy blocked enabling ${provider.display_name}.`)
    } finally {
      setBusyKey(null)
    }
  }

  async function handleTestNotification(e: FormEvent) {
    e.preventDefault()
    setSendingNotif(true)
    setError(null)
    setActionMsg(null)
    try {
      const res = await integrationsApi.dispatchAdminNotification({
        channel_type: notifChannel,
        recipient: notifRecipient.trim(),
        subject: notifSubject.trim(),
        event_type: 'admin_governance_test',
        payload_summary: 'Governance verification notification dispatched from Admin Integration Ops.',
        idempotency_key: `admin-notif-${Date.now()}`,
      })
      setActionMsg(
        `Notification ${res.data.channel}: status=${res.data.status} (recipient ${res.data.recipient_masked})`
      )
      await loadOverview()
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(msg || 'Notification dispatch failed.')
    } finally {
      setSendingNotif(false)
    }
  }

  if (loading && !overview) {
    return (
      <div className="space-y-4">
        <LoadingSkeleton className="h-10 w-80" />
        <LoadingSkeleton className="h-44" />
        <LoadingSkeleton className="h-72" />
      </div>
    )
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-start justify-between gap-4">
        <PageHeader>
          <h1 className="text-h1 font-semibold text-text-primary">
            External Integrations &amp; Governance
          </h1>
          <p className="mt-1 text-sm text-text-secondary">
            Official government provider discovery catalog, policy gates, circuit breakers, signed
            webhooks, and notification outbox monitoring (no NGO ledger access).
          </p>
        </PageHeader>
        <Button variant="secondary" onClick={() => void loadOverview()} disabled={loading}>
          Refresh Status
        </Button>
      </div>

      {error && <ErrorPanel message={error} />}
      {actionMsg && <Alert variant="info" message={actionMsg} />}

      {overview && (
        <>
          <Alert
            variant="warning"
            title="Live Government Integrations: FAIL-CLOSED PENDING DECISION D-16"
            message={`Environment: ${overview.environment} | Production Govt Go: ${
              overview.governance_posture.production_government_integrations_go ? 'YES' : 'NO'
            } | Email mode: ${overview.governance_posture.notification_email_mode} | SMS enabled: ${
              overview.governance_posture.notification_sms_enabled ? 'true' : 'false'
            }. Unapproved government portals remain blocked; no fake live API data is synthesized as real.`}
          />

          <Card
            title="Official Government & Sandbox Provider Catalog"
            subtitle="Discovered from official .gov.in / .nic.in documentation. Secret references only; raw keys are never stored."
          >
            <div className="overflow-x-auto">
              <table className="min-w-full text-sm border-collapse">
                <thead>
                  <tr className="border-b border-border-default text-left text-xs text-text-muted uppercase">
                    <th className="py-2 pr-4">Provider</th>
                    <th className="py-2 pr-4">Classification</th>
                    <th className="py-2 pr-4">Mode / Auth</th>
                    <th className="py-2 pr-4">Circuit &amp; State</th>
                    <th className="py-2">Governance Controls</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-default">
                  {overview.providers.map((p) => (
                    <tr key={p.provider_key} className="align-top">
                      <td className="py-3 pr-4">
                        <p className="font-medium text-text-primary">{p.display_name}</p>
                        <p className="text-xs text-text-muted">
                          {p.official_portal_url} · key: <code>{p.provider_key}</code>
                        </p>
                        {p.notes && <p className="mt-1 text-xs text-text-secondary max-w-md">{p.notes}</p>}
                      </td>
                      <td className="py-3 pr-4 space-y-1">
                        <Badge label={mapProviderConnectorStatus(p)} variant={step08StatusVariant(mapProviderConnectorStatus(p))} />
                        <Badge label={p.discovery_classification} variant={classificationVariant(p.discovery_classification)} />
                        {p.is_synthetic && <Badge label="SYNTHETIC ONLY" variant="info" />}
                      </td>
                      <td className="py-3 pr-4 text-xs text-text-secondary">
                        <p>Mode: {p.integration_mode}</p>
                        <p>Auth: {p.auth_type}</p>
                        <p>Secret Ref: {p.secret_ref_name ?? 'None'}</p>
                      </td>
                      <td className="py-3 pr-4 text-xs">
                        <Badge
                          label={p.is_enabled ? 'Enabled' : 'Blocked / Disabled'}
                          variant={p.is_enabled ? 'success' : 'default'}
                        />
                        <p className="mt-1 text-text-muted">
                          Circuit: <strong>{p.circuit_state}</strong> (failures: {p.consecutive_failures})
                        </p>
                        {p.last_health_status && (
                          <p className="text-text-muted">Last check: {p.last_health_status}</p>
                        )}
                      </td>
                      <td className="py-3 space-x-2 whitespace-nowrap">
                        <Button
                          variant="secondary"
                          disabled={busyKey === p.provider_key}
                          onClick={() => void handleHealthCheck(p)}
                        >
                          Health Check
                        </Button>
                        <Button
                          variant="secondary"
                          disabled={busyKey === p.provider_key}
                          onClick={() => void handleToggleSynthetic(p)}
                        >
                          {p.is_enabled ? 'Disable' : 'Attempt Enable'}
                        </Button>
                        {p.circuit_state !== 'closed' && (
                          <Button
                            variant="secondary"
                            disabled={busyKey === p.provider_key}
                            onClick={() => void handleResetCircuit(p)}
                          >
                            Reset Circuit
                          </Button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>

          <Card
            title="Real-World Permitted Data Sources Registry & Live Sync"
            subtitle="Open-licensed APIs & feeds (World Bank, IATI XML, UN SDG India) vs. CAPTCHA/auth-gated portals (documented honestly, never bypassed)."
          >
            <div className="flex flex-wrap gap-2 mb-4">
              {(['world_bank_india', 'iati_public_xml', 'un_sdg_india'] as const).map((sk) => (
                <Button
                  key={sk}
                  variant="secondary"
                  disabled={syncingKey !== null}
                  isLoading={syncingKey === sk}
                  onClick={() => void handleSyncPublicSource(sk)}
                >
                  Sync Live: {sk}
                </Button>
              ))}
            </div>
            <div className="overflow-x-auto">
              <table className="min-w-full text-xs border-collapse">
                <thead>
                  <tr className="border-b border-border-default text-left text-text-muted uppercase">
                    <th className="py-2 pr-4">Data Source</th>
                    <th className="py-2 pr-4">Status</th>
                    <th className="py-2 pr-4">License &amp; Auth</th>
                    <th className="py-2">Formats</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-default">
                  {dataSources.map((ds) => (
                    <tr key={ds.source_key}>
                      <td className="py-2 pr-4">
                        <p className="font-medium text-text-primary">{ds.display_name}</p>
                        <p className="text-[11px] text-text-muted">{ds.official_url}</p>
                      </td>
                      <td className="py-2 pr-4 space-y-1">
                        <Badge
                          label={mapDataSourceStatus(ds)}
                          variant={step08StatusVariant(mapDataSourceStatus(ds))}
                        />
                        <Badge
                          label={ds.status}
                          variant={
                            ds.status === 'PUBLIC_API_ACCESSIBLE' || ds.status === 'PUBLIC_DATA_AVAILABLE'
                              ? 'success'
                              : ds.status === 'CAPTCHA_PROTECTED'
                                ? 'warning'
                                : 'default'
                          }
                        />
                      </td>
                      <td className="py-2 pr-4 text-text-secondary">
                        <p>{ds.license_name ?? 'Standard Terms'}</p>
                        <p className="text-[11px] text-text-muted">{ds.auth_requirement}</p>
                      </td>
                      <td className="py-2 text-text-muted">{ds.supported_formats.join(', ')}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            {ingestBatches.length > 0 && (
              <div className="mt-4 pt-3 border-t border-border-default space-y-1.5 text-xs">
                <p className="font-semibold text-text-secondary">Recent Universal Ingestion Batches</p>
                {ingestBatches.slice(0, 5).map((b) => (
                  <div key={b.id || b.created_at} className="flex justify-between text-text-muted">
                    <span>
                      {b.source_key} ({b.ingest_format}) · {b.environment_scope}
                    </span>
                    <span>
                      {b.status} · {b.committed_records}/{b.total_records} committed
                    </span>
                  </div>
                ))}
              </div>
            )}
          </Card>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Card
              title="Notification Outbox Dispatch & Safety Gate"
              subtitle="Email captures cleanly in local_capture mode without external mail servers; SMS fails closed while disabled."
            >
              <form onSubmit={handleTestNotification} className="space-y-3 mb-4">
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <Select
                    id="notif-channel"
                    label="Channel"
                    value={notifChannel}
                    onChange={(e) => setNotifChannel(e.target.value as 'email' | 'sms')}
                  >
                    <option value="email">Email (local_capture / SMTP)</option>
                    <option value="sms">SMS (Expected Fail-Closed)</option>
                  </Select>
                  <Input
                    id="notif-recipient"
                    label="Recipient"
                    required
                    value={notifRecipient}
                    onChange={(e) => setNotifRecipient(e.target.value)}
                  />
                </div>
                <Input
                  id="notif-subject"
                  label="Subject"
                  required
                  value={notifSubject}
                  onChange={(e) => setNotifSubject(e.target.value)}
                />
                <Button type="submit" variant="primary" isLoading={sendingNotif} loadingText="Dispatching...">
                  Dispatch Notification Event
                </Button>
              </form>

              <div className="space-y-2 text-xs">
                {overview.recent_notifications.length === 0 ? (
                  <p className="text-text-muted">No outbox events recorded yet.</p>
                ) : (
                  overview.recent_notifications.slice(0, 6).map((n) => (
                    <div key={n.id} className="p-2.5 rounded border border-border-default flex items-center justify-between gap-2">
                      <div>
                        <p className="font-medium text-text-primary">{n.subject}</p>
                        <p className="text-text-muted">
                          {n.channel} → {n.recipient_masked} · attempts: {n.attempts}
                          {n.status === 'captured_local' ? ' (captured locally, not sent externally)' : ''}
                        </p>
                      </div>
                      <div className="flex items-center gap-2">
                        <Badge
                          label={n.status}
                          variant={n.status === 'captured_local' || n.status === 'sent' ? 'success' : 'warning'}
                        />
                        {n.status !== 'sent' && (
                          <Button
                            size="sm"
                            variant="tertiary"
                            isLoading={retryingNotifId === n.id}
                            onClick={() => void handleRetryNotification(n.id)}
                          >
                            Retry
                          </Button>
                        )}
                      </div>
                    </div>
                  ))
                )}
              </div>
            </Card>

            <Card
              title="Recent Integration Sync Runs & Signed Webhooks"
              subtitle="Operational status, latency, SHA-256 response digests, and replay protection log."
            >
              <div className="space-y-2 text-xs">
                {overview.recent_sync_runs.length === 0 ? (
                  <p className="text-text-muted">No synchronization runs recorded yet.</p>
                ) : (
                  overview.recent_sync_runs.slice(0, 8).map((r) => (
                    <div key={r.id} className="p-2.5 rounded border border-border-default flex items-center justify-between gap-2">
                      <div>
                        <p className="font-medium text-text-primary">
                          {r.provider_key} · {r.operation}
                        </p>
                        <p className="text-text-muted">
                          persisted: {r.records_persisted} · discrepancies: {r.discrepancies_detected}
                          {r.latency_ms != null ? ` · ${r.latency_ms}ms` : ''}
                        </p>
                        {r.error_code && (
                          <p className="text-danger">{r.error_code}: {r.safe_error_message}</p>
                        )}
                      </div>
                      <Badge
                        label={r.status}
                        variant={r.status === 'succeeded' ? 'success' : r.status === 'blocked_by_policy' ? 'warning' : 'danger'}
                      />
                    </div>
                  ))
                )}
              </div>
            </Card>
          </div>
        </>
      )}
    </div>
  )
}
