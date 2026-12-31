import { useEffect, useState } from 'react'
import {
  ingestionApi,
  type UniversalIngestionBatchDto,
} from '@/lib/api'
import { Alert } from '@/components/Alert'
import { Badge } from '@/components/Badge'
import { Button } from '@/components/Button'
import { Card } from '@/components/Card'
import { ErrorPanel } from '@/components/ErrorPanel'
import { Input, Select, Textarea } from '@/components/FormField'

interface UniversalIngestionPanelProps {
  orgId: string
  canWrite: boolean
  onCommitted?: () => void
}

export function UniversalIngestionPanel({ orgId, canWrite, onCommitted }: UniversalIngestionPanelProps) {
  const [batches, setBatches] = useState<UniversalIngestionBatchDto[]>([])
  const [mode, setMode] = useState<'file' | 'manual'>('file')
  const [ingestFormat, setIngestFormat] = useState<'csv' | 'xlsx' | 'json' | 'xml' | 'pdf'>('xlsx')
  const [targetEntity, setTargetEntity] = useState<'expenditure' | 'grant' | 'organization' | 'mixed_activity'>('expenditure')
  const [dataOrigin, setDataOrigin] = useState('NGO_SUBMITTED')
  const [file, setFile] = useState<File | null>(null)
  const [manualJson, setManualJson] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [previewBatch, setPreviewBatch] = useState<UniversalIngestionBatchDto | null>(null)

  async function loadBatches() {
    if (!orgId) return
    try {
      const res = await ingestionApi.listOrgBatches(orgId)
      setBatches(res.data)
    } catch {
      // keep silent on optional initial load
    }
  }

  useEffect(() => {
    void loadBatches()
  }, [orgId])

  async function handleStage(previewOnly: boolean) {
    if (!orgId) return
    setBusy(true)
    setError(null)
    setNotice(null)
    try {
      let res: { data: UniversalIngestionBatchDto }
      if (mode === 'file') {
        if (!file) {
          setError('Please select a file (.csv, .xlsx, .json, .xml, or .pdf) to ingest.')
          setBusy(false)
          return
        }
        res = await ingestionApi.uploadOrgFile(orgId, {
          file,
          ingest_format: ingestFormat,
          target_entity: targetEntity,
          data_origin: dataOrigin,
          preview_only: previewOnly,
          auto_commit: false,
        })
      } else {
        const parsed = JSON.parse(manualJson)
        const records = Array.isArray(parsed) ? parsed : [parsed]
        res = await ingestionApi.submitManual(orgId, {
          target_entity: targetEntity,
          data_origin: dataOrigin,
          records,
          preview_only: previewOnly,
          auto_commit: false,
        })
      }
      setPreviewBatch(res.data)
      setNotice(
        previewOnly
          ? `Dry-run preview ready: ${res.data.valid_records} valid, ${res.data.duplicate_records} duplicates, ${res.data.failed_records} failed.`
          : `Batch staged (${res.data.id}): ${res.data.valid_records} valid records ready to commit.`
      )
      if (!previewOnly) await loadBatches()
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(msg || (err instanceof Error ? err.message : 'Unable to stage ingestion payload.'))
    } finally {
      setBusy(false)
    }
  }

  async function handleCommit(batchId: string) {
    setBusy(true)
    setError(null)
    setNotice(null)
    try {
      const res = await ingestionApi.commitBatch(orgId, batchId)
      setPreviewBatch(res.data)
      setNotice(`Committed ${res.data.committed_records} normalized record(s) cleanly.`)
      await loadBatches()
      onCommitted?.()
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(msg || 'Failed to commit staged batch.')
    } finally {
      setBusy(false)
    }
  }

  async function handleRollback(batchId: string) {
    setBusy(true)
    setError(null)
    try {
      const res = await ingestionApi.rollbackBatch(orgId, batchId, 'User requested batch rollback from Ingestion Center')
      setNotice(`Batch ${batchId} rolled back (${res.data.status}).`)
      await loadBatches()
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(msg || 'Failed to roll back batch.')
    } finally {
      setBusy(false)
    }
  }

  async function handleDownloadErrors(batchId: string) {
    try {
      const blob = await ingestionApi.downloadErrorsCsv(orgId, batchId)
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `ingestion-errors-${batchId}.csv`
      a.click()
      URL.revokeObjectURL(url)
    } catch {
      setError('Unable to export failed ingestion rows.')
    }
  }

  return (
    <Card
      title="Multi-Format Data Ingestion Center"
      subtitle="Ingest CSV, Excel (.xlsx), JSON, IATI XML, PDF metadata, or manual entries with dry-run preview, deduplication, atomic commit, rollback, and audit trail."
    >
      <div className="space-y-4">
        {error && <ErrorPanel message={error} />}
        {notice && <Alert variant="info" message={notice} onDismiss={() => setNotice(null)} />}

        {canWrite && (
          <div className="space-y-3 rounded-lg border border-border-default p-4 bg-surface-subtle/30">
            <div className="flex flex-wrap gap-2">
              <Button
                type="button"
                size="sm"
                variant={mode === 'file' ? 'primary' : 'secondary'}
                onClick={() => setMode('file')}
              >
                File Upload (CSV / XLSX / JSON / XML / PDF)
              </Button>
              <Button
                type="button"
                size="sm"
                variant={mode === 'manual' ? 'primary' : 'secondary'}
                onClick={() => setMode('manual')}
              >
                Manual Structured Entry
              </Button>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <Select
                id="univ-target-entity"
                label="Target Entity"
                value={targetEntity}
                onChange={(e) => setTargetEntity(e.target.value as typeof targetEntity)}
              >
                <option value="expenditure">Expenditures</option>
                <option value="grant">Grants</option>
                <option value="mixed_activity">IATI / Mixed Grant Activity</option>
              </Select>
              <Select
                id="univ-data-origin"
                label="Data Origin Label"
                value={dataOrigin}
                onChange={(e) => setDataOrigin(e.target.value)}
              >
                <option value="NGO_SUBMITTED">NGO_SUBMITTED</option>
                <option value="OFFICIAL_PUBLIC">OFFICIAL_PUBLIC</option>
                <option value="INTERNATIONAL_PUBLIC">INTERNATIONAL_PUBLIC</option>
                <option value="THIRD_PARTY_PUBLIC">THIRD_PARTY_PUBLIC</option>
              </Select>
              {mode === 'file' && (
                <Select
                  id="univ-format"
                  label="Input Format"
                  value={ingestFormat}
                  onChange={(e) => setIngestFormat(e.target.value as typeof ingestFormat)}
                >
                  <option value="xlsx">Excel (.xlsx)</option>
                  <option value="csv">CSV (.csv)</option>
                  <option value="json">JSON (.json)</option>
                  <option value="xml">IATI / XML (.xml)</option>
                  <option value="pdf">Permitted PDF (.pdf)</option>
                </Select>
              )}
            </div>

            {mode === 'file' ? (
              <Input
                id="univ-file-input"
                type="file"
                label="Upload Source File"
                accept=".csv,.xlsx,.json,.xml,.pdf"
                onChange={(e) => setFile(e.target.files?.[0] ?? null)}
              />
            ) : (
              <div className="space-y-2">
                <div className="flex flex-wrap items-center gap-2">
                  <Button
                    type="button"
                    size="sm"
                    variant="tertiary"
                    onClick={() => {
                      if (targetEntity === 'grant') {
                        setManualJson(
                          JSON.stringify(
                            [
                              {
                                grant_name: 'Community Health Equipment Grant',
                                funding_source: 'State CSR Partner',
                                sanction_reference: 'CSR-2026-SAMPLE-01',
                                award_amount: '250000.00',
                                currency: 'INR',
                                financial_year: '2026-27',
                                start_date: '2026-04-01',
                              },
                            ],
                            null,
                            2
                          )
                        )
                      } else {
                        setManualJson(
                          JSON.stringify(
                            [
                              {
                                transaction_reference: `MAN-${Date.now().toString().slice(-6)}`,
                                expense_date: '2026-05-15',
                                description: 'Field medical supply procurement',
                                category: 'Medical Supplies',
                                amount: '12500.00',
                                currency: 'INR',
                              },
                            ],
                            null,
                            2
                          )
                        )
                      }
                    }}
                  >
                    Insert Manual Entry Template
                  </Button>
                  <span className="text-[11px] text-text-muted">
                    Use decimal strings for amounts and ISO dates (YYYY-MM-DD); stage dry-run preview before committing.
                  </span>
                </div>
                <Textarea
                  id="univ-manual-json"
                  label="Manual Records JSON Array"
                  rows={5}
                  value={manualJson}
                  onChange={(e) => setManualJson(e.target.value)}
                />
              </div>
            )}

            <div className="flex flex-wrap gap-2">
              <Button type="button" variant="secondary" isLoading={busy} onClick={() => void handleStage(true)}>
                Dry-Run Preview
              </Button>
              <Button type="button" variant="primary" isLoading={busy} onClick={() => void handleStage(false)}>
                Stage Batch for Commit
              </Button>
              {previewBatch?.id && previewBatch.status === 'staged' && (
                <Button type="button" variant="primary" isLoading={busy} onClick={() => void handleCommit(previewBatch.id!)}>
                  Commit Staged Batch ({previewBatch.valid_records})
                </Button>
              )}
            </div>
          </div>
        )}

        {previewBatch && (
          <div className="rounded border border-border-default p-3 text-xs space-y-2">
            <div className="flex flex-wrap items-center gap-2">
              <Badge label={previewBatch.status.toUpperCase()} variant={previewBatch.status === 'committed' ? 'success' : 'info'} />
              <span>
                Total: {previewBatch.total_records} · Valid: {previewBatch.valid_records} · Duplicate:{' '}
                {previewBatch.duplicate_records} · Failed: {previewBatch.failed_records}
              </span>
            </div>
            {previewBatch.preview_rows.length > 0 && (
              <pre className="bg-surface-subtle p-2 rounded overflow-x-auto text-[11px]">
                {JSON.stringify(previewBatch.preview_rows.slice(0, 3), null, 2)}
              </pre>
            )}
          </div>
        )}

        {batches.length > 0 && (
          <div className="space-y-2 text-xs">
            <p className="font-semibold text-text-secondary">Organization Universal Ingestion Batches</p>
            {batches.slice(0, 8).map((b) => (
              <div key={b.id || b.created_at} className="p-2.5 rounded border border-border-default flex flex-wrap items-center justify-between gap-2">
                <div>
                  <p className="font-medium text-text-primary">
                    {b.original_filename || b.source_key} ({b.ingest_format.toUpperCase()} → {b.target_entity})
                  </p>
                  <p className="text-text-muted">
                    {b.status} · valid {b.valid_records}/{b.total_records} · committed {b.committed_records}
                  </p>
                </div>
                <div className="flex gap-2">
                  {b.id && b.failed_records > 0 && (
                    <Button size="sm" variant="tertiary" onClick={() => void handleDownloadErrors(b.id!)}>
                      Errors CSV
                    </Button>
                  )}
                  {canWrite && b.id && b.status === 'staged' && (
                    <Button size="sm" variant="primary" onClick={() => void handleCommit(b.id!)}>
                      Commit
                    </Button>
                  )}
                  {canWrite && b.id && (b.status === 'staged' || b.status === 'committed') && (
                    <Button size="sm" variant="secondary" onClick={() => void handleRollback(b.id!)}>
                      Rollback
                    </Button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </Card>
  )
}
