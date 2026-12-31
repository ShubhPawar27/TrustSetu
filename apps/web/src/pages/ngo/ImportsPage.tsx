import { PageHeader } from '@/components/PageHeader'
import { useEffect, useId, useRef, useState, type DragEvent } from 'react'
import { Link, useLocation, useParams, useSearchParams } from 'react-router-dom'
import {
  explainmyalertApi,
  formatBytes,
  importsApi,
  organizationsApi,
  type ImportBatchDto,
  type ImportContractDto,
  type ImportPreviewDto,
  type ImportValidationSummaryDto,
  type InvalidInputExplanationDto,
  type OrgFinancialSummaryDto,
} from '@/lib/api'
import { useAuth } from '@/features/auth/AuthContext'
import { canManageNgoFinance, formatINR, getNgoMemberships } from '@/lib/permissions'
import { Alert } from '@/components/Alert'
import { Badge } from '@/components/Badge'
import { Button } from '@/components/Button'
import { Card } from '@/components/Card'
import { DataTable, type TableColumn } from '@/components/DataTable'
import { EmptyState } from '@/components/EmptyState'
import { ErrorPanel } from '@/components/ErrorPanel'
import { FinancialMetricTile } from '@/components/FinancialMetricTile'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import { Pagination } from '@/components/Pagination'
import { UniversalIngestionPanel } from '@/components/UniversalIngestionPanel'

type WizardStep = 1 | 2 | 3 | 4 | 5

function importStatusBadgeVariant(
  status: string
): 'default' | 'success' | 'warning' | 'danger' | 'info' {
  switch (status) {
    case 'committed':
      return 'success'
    case 'validated':
      return 'info'
    case 'validating':
    case 'uploaded':
      return 'warning'
    case 'failed':
      return 'danger'
    default:
      return 'default'
  }
}

function stepFromBatch(batch: ImportBatchDto): WizardStep {
  if (batch.status === 'committed') return 5
  if (batch.status === 'validated') return 3
  if (batch.status === 'failed') return 3
  return 2
}

function newImportIdempotencyKey(): string {
  return `csv-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`
}

export function ImportsPage() {
  const { organizationId } = useParams<{ organizationId: string }>()
  const [searchParams, setSearchParams] = useSearchParams()
  const location = useLocation()
  const { user } = useAuth()
  const isReviewerRoute = location.pathname.startsWith('/review/')
  const memberships = getNgoMemberships(user)
  const orgId = organizationId ?? memberships[0]?.organization_id ?? ''
  const basePath = isReviewerRoute ? `/review/organizations/${orgId}` : `/dashboard/${orgId}`
  const canWrite = !isReviewerRoute && canManageNgoFinance(user, orgId)

  const fileInputId = useId()
  const fileInputRef = useRef<HTMLInputElement | null>(null)

  // Contract & Org summary
  const [contract, setContract] = useState<ImportContractDto | null>(null)
  const [orgSummary, setOrgSummary] = useState<OrgFinancialSummaryDto | null>(null)

  // Wizard State
  const [activeStep, setActiveStep] = useState<WizardStep>(1)
  const [selectedFile, setSelectedFile] = useState<File | null>(null)
  const [isDragging, setIsDragging] = useState(false)
  const [idempotencyKey, setIdempotencyKey] = useState<string>(newImportIdempotencyKey)
  const [uploadProgress, setUploadProgress] = useState<number | null>(null)
  const [uploading, setUploading] = useState(false)
  const [validating, setValidating] = useState(false)
  const [committing, setCommitting] = useState(false)
  const [confirmChecked, setConfirmChecked] = useState(false)

  // Current Batch + Preview + Validation/Commit Results
  const [activeBatch, setActiveBatch] = useState<ImportBatchDto | null>(null)
  const [preview, setPreview] = useState<ImportPreviewDto | null>(null)
  const [previewPage, setPreviewPage] = useState(1)
  const [validationSummary, setValidationSummary] = useState<ImportValidationSummaryDto | null>(null)
  const [validationExplanation, setValidationExplanation] = useState<InvalidInputExplanationDto | null>(null)
  const [explainingErrIdx, setExplainingErrIdx] = useState<number | null>(null)
  const [commitResult, setCommitResult] = useState<{
    committed_count: number
    committed_total_amount: string
    idempotent_replay?: boolean
  } | null>(null)

  // Import History
  const [history, setHistory] = useState<ImportBatchDto[]>([])
  const [historyMeta, setHistoryMeta] = useState({ page: 1, page_size: 10, total: 0, total_pages: 0 })
  const [historyLoading, setHistoryLoading] = useState(true)
  const [statusFilter, setStatusFilter] = useState('')

  // Messages
  const [errorMsg, setErrorMsg] = useState<string | null>(null)
  const [infoMsg, setInfoMsg] = useState<string | null>(null)
  const [downloadingTemplate, setDownloadingTemplate] = useState(false)
  const [exportingErrors, setExportingErrors] = useState(false)

  const loadContractAndSummary = async () => {
    if (!orgId) return
    try {
      const [cRes, sRes] = await Promise.all([
        importsApi.getContract(orgId),
        organizationsApi.financialSummary(orgId),
      ])
      setContract(cRes.data)
      setOrgSummary(sRes.data)
    } catch {
      // Errors surfaced when primary actions or history load
    }
  }

  const loadHistory = async (pageOverride?: number) => {
    if (!orgId) return
    setHistoryLoading(true)
    try {
      const res = await importsApi.list(orgId, {
        status: statusFilter || undefined,
        page: pageOverride ?? historyMeta.page,
        page_size: historyMeta.page_size,
      })
      setHistory(res.data)
      if (res.meta) setHistoryMeta(res.meta)
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setErrorMsg(apiErr || 'Unable to load CSV import history.')
    } finally {
      setHistoryLoading(false)
    }
  }

  const openBatch = async (importId: string, page = 1, keepStep?: WizardStep) => {
    if (!orgId) return
    setErrorMsg(null)
    try {
      const res = await importsApi.get(orgId, importId, {
        include_preview: true,
        preview_page: page,
        preview_page_size: 20,
      })
      setActiveBatch(res.data)
      setPreview(res.preview)
      setPreviewPage(page)
      setConfirmChecked(false)
      if (res.data.status === 'committed') {
        setCommitResult({
          committed_count: res.data.committed_expenditure_count,
          committed_total_amount: validationSummary?.total_valid_amount ?? '',
        })
      } else {
        setCommitResult(null)
      }
      setActiveStep(keepStep ?? stepFromBatch(res.data))
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setErrorMsg(apiErr || 'Unable to load CSV import batch details.')
    }
  }

  useEffect(() => {
    void loadContractAndSummary()
    void loadHistory(1)
    const batchParam = searchParams.get('batch')
    if (batchParam) {
      void openBatch(batchParam, 1)
    }
  }, [orgId])

  useEffect(() => {
    void loadHistory(1)
  }, [statusFilter])

  const validateSelectedFile = (candidate: File | null) => {
    setErrorMsg(null)
    if (!candidate) {
      setSelectedFile(null)
      return
    }
    if (!candidate.name.toLowerCase().endsWith('.csv')) {
      setErrorMsg('Only .csv files are accepted for bulk expenditure import.')
      setSelectedFile(null)
      return
    }
    if (candidate.size === 0) {
      setErrorMsg('Selected CSV file is empty (0 bytes).')
      setSelectedFile(null)
      return
    }
    const maxBytes = contract?.limits.max_file_size_bytes ?? 5_242_880
    if (candidate.size > maxBytes) {
      setErrorMsg(`CSV file exceeds the maximum allowed size (${formatBytes(maxBytes)}).`)
      setSelectedFile(null)
      return
    }
    setSelectedFile(candidate)
    setIdempotencyKey(newImportIdempotencyKey())
  }

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    e.stopPropagation()
    setIsDragging(false)
    if (!canWrite || uploading) return
    validateSelectedFile(e.dataTransfer.files?.[0] ?? null)
  }

  const handleDownloadTemplate = async () => {
    setDownloadingTemplate(true)
    setErrorMsg(null)
    try {
      const blob = await importsApi.downloadTemplate(orgId)
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = 'trustsetu_expenditure_import_template.csv'
      document.body.appendChild(a)
      a.click()
      a.remove()
      URL.revokeObjectURL(url)
    } catch {
      setErrorMsg('Unable to download CSV template.')
    } finally {
      setDownloadingTemplate(false)
    }
  }

  const handleUpload = async () => {
    if (!selectedFile || !canWrite) return
    setUploading(true)
    setUploadProgress(0)
    setErrorMsg(null)
    setInfoMsg(null)
    try {
      const res = await importsApi.upload(
        orgId,
        { file: selectedFile, idempotency_key: idempotencyKey },
        (pct) => setUploadProgress(pct)
      )
      setSearchParams({ batch: res.data.id })
      setInfoMsg(
        res.idempotent_replay
          ? `Idempotent replay: loaded existing batch ${res.data.id}.`
          : `Uploaded ${res.data.original_filename} privately (SHA-256 ${res.data.file_sha256.slice(0, 12)}…).`
      )
      await Promise.all([openBatch(res.data.id, 1, 2), loadHistory(1)])
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      const details = (
        err as { response?: { data?: { error?: { details?: Array<{ message: string }> } } } }
      )?.response?.data?.error?.details
      setErrorMsg(details?.[0]?.message || apiErr || 'CSV upload failed.')
    } finally {
      setUploading(false)
    }
  }

  const handleValidate = async () => {
    if (!activeBatch || !canWrite) return
    setValidating(true)
    setErrorMsg(null)
    setInfoMsg(null)
    try {
      const res = await importsApi.validate(orgId, activeBatch.id)
      setActiveBatch(res.data)
      setValidationSummary(res.validation_summary)
      setConfirmChecked(false)
      setActiveStep(3)
      if (res.data.status === 'validated') {
        setInfoMsg(
          `Validation succeeded: ${res.validation_summary.valid_rows} valid row(s) totaling ${formatINR(res.validation_summary.total_valid_amount)}.`
        )
      } else {
        setErrorMsg(
          `Validation found ${res.validation_summary.total_error_count} error(s) across ${res.validation_summary.invalid_rows} row(s). Correct the CSV and upload again.`
        )
      }
      await loadHistory(1)
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setErrorMsg(apiErr || 'CSV validation failed.')
    } finally {
      setValidating(false)
    }
  }

  const handleCommit = async () => {
    if (!activeBatch || !canWrite || !confirmChecked) return
    setCommitting(true)
    setErrorMsg(null)
    setInfoMsg(null)
    try {
      const res = await importsApi.commit(orgId, activeBatch.id, true)
      setActiveBatch(res.data)
      setCommitResult({
        committed_count: res.committed_count,
        committed_total_amount: res.committed_total_amount,
        idempotent_replay: res.idempotent_replay,
      })
      setActiveStep(5)
      setInfoMsg(
        res.idempotent_replay
          ? `Batch was already committed (${res.committed_count} records); no duplicate expenditures were created.`
          : `Committed ${res.committed_count} expenditures totaling ${formatINR(res.committed_total_amount)}.`
      )
      await Promise.all([loadContractAndSummary(), loadHistory(1)])
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setErrorMsg(apiErr || 'CSV import commit failed and was rolled back.')
      await openBatch(activeBatch.id, previewPage, 3)
      await loadHistory(1)
    } finally {
      setCommitting(false)
    }
  }

  const handleExportErrors = async () => {
    if (!activeBatch) return
    setExportingErrors(true)
    try {
      const blob = await importsApi.exportErrorsCsv(orgId, activeBatch.id)
      const url = URL.createObjectURL(blob)
      const a = document.createElement('a')
      a.href = url
      a.download = `import_${activeBatch.id}_errors.csv`
      document.body.appendChild(a)
      a.click()
      a.remove()
      URL.revokeObjectURL(url)
    } catch {
      setErrorMsg('Unable to export validation errors CSV.')
    } finally {
      setExportingErrors(false)
    }
  }

  const resetWizard = () => {
    setActiveBatch(null)
    setPreview(null)
    setValidationSummary(null)
    setCommitResult(null)
    setSelectedFile(null)
    setUploadProgress(null)
    setConfirmChecked(false)
    setErrorMsg(null)
    setInfoMsg(null)
    setIdempotencyKey(newImportIdempotencyKey())
    setSearchParams({})
    setActiveStep(1)
  }

  const historyColumns: Array<TableColumn<ImportBatchDto>> = [
    {
      key: 'file',
      header: 'Source CSV & Batch ID',
      render: (b) => (
        <div className="space-y-0.5">
          <p className="font-semibold text-text-primary">{b.original_filename}</p>
          <p className="text-xs font-mono text-text-muted">{b.id}</p>
        </div>
      ),
    },
    {
      key: 'rows',
      header: 'Rows (Total / Valid / Invalid)',
      render: (b) => (
        <span className="text-xs text-text-secondary">
          {b.total_rows !== null ? `${b.total_rows} / ${b.valid_rows ?? 0} / ${b.invalid_rows ?? 0}` : 'Unvalidated'}
        </span>
      ),
    },
    {
      key: 'status',
      header: 'Status & Committed',
      render: (b) => (
        <div className="space-y-1">
          <Badge label={b.status.toUpperCase()} variant={importStatusBadgeVariant(b.status)} />
          <p className="text-[11px] text-text-muted">
            {b.status === 'committed'
              ? `${b.committed_expenditure_count} rows · ${new Date(b.committed_at!).toLocaleString('en-IN')}`
              : b.uploaded_by_name
                ? `Uploaded by ${b.uploaded_by_name}`
                : new Date(b.created_at).toLocaleString('en-IN')}
          </p>
        </div>
      ),
    },
    {
      key: 'actions',
      header: 'Action',
      align: 'right',
      render: (b) => (
        <Button size="sm" variant="tertiary" onClick={() => void openBatch(b.id, 1)}>
          Inspect →
        </Button>
      ),
    },
  ]

  const stepsMeta: Array<{ step: WizardStep; label: string }> = [
    { step: 1, label: '1. Upload CSV' },
    { step: 2, label: '2. Preview Rows' },
    { step: 3, label: '3. Validate' },
    { step: 4, label: '4. Review & Commit' },
    { step: 5, label: '5. Results' },
  ]

  return (
    <div className="page-layout space-y-6">
      <PageHeader className="flex flex-wrap items-start justify-between gap-4 border-b border-border-default pb-4">
        <div>
          <div className="text-xs text-text-muted mb-1">
            <Link to={`${basePath}/expenditures`} className="text-link hover:underline">
              ← Back to Expenditure Ledger
            </Link>
          </div>
          <h1 className="text-h1 font-semibold text-text-primary">Bulk Expenditure CSV Import</h1>
          <p className="text-sm text-text-secondary mt-1">
            Upload, preview, validate every row, confirm, and atomically commit INR expenditures
            without partial imports or duplicate postings.
          </p>
        </div>
        {canWrite && activeBatch && (
          <Button variant="secondary" onClick={resetWizard}>
            + Start New CSV Import
          </Button>
        )}
      </PageHeader>

      {infoMsg && <Alert variant="info" message={infoMsg} onDismiss={() => setInfoMsg(null)} />}
      {errorMsg && <ErrorPanel message={errorMsg} />}

      {/* 5-Step Stepper */}
      {canWrite && (
        <nav aria-label="CSV Import Steps" className="grid grid-cols-2 sm:grid-cols-5 gap-2">
          {stepsMeta.map(({ step, label }) => {
            const isCurrent = activeStep === step
            const isDone = activeStep > step
            return (
              <div
                key={step}
                aria-current={isCurrent ? 'step' : undefined}
                className={`px-3 py-2 rounded-md border text-xs font-semibold text-center ${
                  isCurrent
                    ? 'border-brand-primary bg-brand-soft text-brand-primary'
                    : isDone
                      ? 'border-success/40 bg-green-50 text-success'
                      : 'border-border-default bg-surface-card text-text-muted'
                }`}
              >
                {label}
              </div>
            )
          })}
        </nav>
      )}

      {/* Step A: Upload */}
      {canWrite && activeStep === 1 && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
          <Card
            className="lg:col-span-2"
            title="Step 1 — Upload CSV File"
            subtitle="Private object storage with SHA-256 duplicate protection and strict UTF-8 parsing"
          >
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2 p-3 rounded bg-surface-subtle border border-border-default">
                <div className="text-xs text-text-secondary">
                  Download the documented template header before preparing your batch.
                </div>
                <Button
                  size="sm"
                  variant="secondary"
                  isLoading={downloadingTemplate}
                  onClick={() => void handleDownloadTemplate()}
                >
                  Download CSV Template
                </Button>
              </div>

              <div
                onDragOver={(e) => {
                  e.preventDefault()
                  if (!uploading) setIsDragging(true)
                }}
                onDragLeave={() => setIsDragging(false)}
                onDrop={handleDrop}
                className={`rounded-lg border-2 border-dashed p-6 text-center transition-colors ${
                  isDragging
                    ? 'border-brand-primary bg-brand-soft/40'
                    : 'border-border-default bg-surface-subtle/40'
                }`}
              >
                <input
                  ref={fileInputRef}
                  id={fileInputId}
                  type="file"
                  accept=".csv,text/csv"
                  disabled={uploading}
                  onChange={(e) => validateSelectedFile(e.target.files?.[0] ?? null)}
                  className="sr-only"
                />
                {selectedFile ? (
                  <div className="space-y-2">
                    <p className="text-sm font-semibold text-text-primary">{selectedFile.name}</p>
                    <p className="text-xs text-text-secondary">{formatBytes(selectedFile.size)}</p>
                    {!uploading && (
                      <div className="flex justify-center gap-2 pt-1">
                        <Button
                          size="sm"
                          variant="secondary"
                          onClick={() => fileInputRef.current?.click()}
                        >
                          Choose Different CSV
                        </Button>
                        <Button
                          size="sm"
                          variant="tertiary"
                          onClick={() => {
                            if (fileInputRef.current) fileInputRef.current.value = ''
                            validateSelectedFile(null)
                          }}
                        >
                          Clear
                        </Button>
                      </div>
                    )}
                  </div>
                ) : (
                  <div className="space-y-2">
                    <p className="text-sm text-text-secondary">
                      Drag and drop a UTF-8 CSV file here, or{' '}
                      <button
                        type="button"
                        onClick={() => fileInputRef.current?.click()}
                        className="text-link font-semibold hover:underline"
                      >
                        browse to select
                      </button>
                    </p>
                    <p className="text-xs text-text-muted">
                      Format: UTF-8 / UTF-8 BOM CSV · Max size:{' '}
                      {formatBytes(contract?.limits.max_file_size_bytes ?? 5_242_880)} · Max rows:{' '}
                      {contract?.limits.max_rows ?? 2000}
                    </p>
                  </div>
                )}
              </div>

              {uploadProgress !== null && uploading && (
                <div className="space-y-1" role="progressbar" aria-valuenow={uploadProgress} aria-valuemin={0} aria-valuemax={100}>
                  <div className="flex justify-between text-xs text-text-secondary">
                    <span>Uploading CSV privately…</span>
                    <span>{uploadProgress}%</span>
                  </div>
                  <div className="w-full h-2 bg-surface-subtle rounded overflow-hidden">
                    <div
                      className="h-full bg-brand-primary transition-all"
                      style={{ width: `${uploadProgress}%` }}
                    />
                  </div>
                </div>
              )}

              <Alert
                variant="info"
                message="Privacy notice: CSV files are stored in encrypted/private object storage, never published on JANVISHWAS, and self-reported import rows do not constitute independent verification."
              />

              <div className="flex justify-end">
                <Button
                  variant="primary"
                  disabled={!selectedFile || uploading}
                  isLoading={uploading}
                  onClick={() => void handleUpload()}
                >
                  Upload &amp; Preview CSV →
                </Button>
              </div>
            </div>
          </Card>

          <Card title="CSV Format & Reference Guide">
            <div className="space-y-3 text-xs text-text-secondary">
              <div>
                <p className="font-semibold text-text-primary">Required Columns</p>
                <p className="font-mono mt-0.5">
                  grant_id, project_id, transaction_reference, expense_date, description, category, amount, currency
                </p>
              </div>
              <div>
                <p className="font-semibold text-text-primary">Optional Columns</p>
                <p className="font-mono mt-0.5">invoice_reference</p>
              </div>
              <div>
                <p className="font-semibold text-text-primary">Formatting Rules</p>
                <ul className="list-disc pl-4 space-y-1 mt-1">
                  <li>Dates: ISO-8601 <code className="font-mono">YYYY-MM-DD</code> only.</li>
                  <li>Amount: Positive decimal INR (<code className="font-mono">&gt; 0.00</code>, max 2 decimals, no commas).</li>
                  <li>Currency: <code className="font-mono">INR</code> only.</li>
                  <li>Grant / Project: Organization-scoped UUID, unique sanction reference, or exact project/grant name.</li>
                </ul>
              </div>
              {contract && (
                <div className="pt-2 border-t border-border-default space-y-2">
                  <p className="font-semibold text-text-primary">
                    Active Org Reference IDs ({contract.available_grants.length} grants,{' '}
                    {contract.available_projects.length} projects)
                  </p>
                  <div className="max-h-36 overflow-y-auto space-y-1">
                    {contract.available_grants.map((g) => (
                      <div key={g.id} className="p-1.5 rounded bg-surface-subtle">
                        <p className="font-medium text-text-primary truncate">{g.grant_name}</p>
                        <p className="font-mono text-[11px] text-text-muted break-all">{g.id}</p>
                      </div>
                    ))}
                    {contract.available_projects.map((p) => (
                      <div key={p.id} className="p-1.5 rounded bg-surface-subtle">
                        <p className="font-medium text-text-primary truncate">Project: {p.name}</p>
                        <p className="font-mono text-[11px] text-text-muted break-all">{p.id}</p>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </Card>
        </div>
      )}

      {/* Step B: Preview */}
      {activeBatch && activeStep === 2 && preview && (
        <Card
          title={`Step 2 — Preview Parsed Rows: ${activeBatch.original_filename}`}
          subtitle={`Batch ID: ${activeBatch.id} · Uploaded ${new Date(activeBatch.created_at).toLocaleString('en-IN')}`}
        >
          <div className="space-y-4">
            <Alert
              variant="warning"
              message="Unvalidated Preview: These rows are parsed from your private CSV file for visual verification. Zero expenditure records have been created and financial totals remain unchanged."
            />

            <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-text-secondary">
              <div className="flex flex-wrap items-center gap-1.5">
                <span className="font-semibold text-text-primary">Mapped Columns:</span>
                {preview.mapped_columns.map((c) => (
                  <Badge key={c} label={c} variant="info" />
                ))}
              </div>
              <span>
                Detected Data Rows: <strong>{preview.total_detected_rows}</strong>
              </span>
            </div>

            {preview.structural_errors.length > 0 && (
              <Alert
                variant="danger"
                message={`Header/structure issues detected (${preview.structural_errors[0].code}): ${preview.structural_errors[0].message}`}
              />
            )}

            <div className="overflow-x-auto border border-border-default rounded-md">
              <table className="min-w-full text-xs">
                <thead className="bg-surface-subtle text-text-secondary">
                  <tr>
                    <th className="px-3 py-2 text-left">Row #</th>
                    <th className="px-3 py-2 text-left">Grant Ref</th>
                    <th className="px-3 py-2 text-left">Project Ref</th>
                    <th className="px-3 py-2 text-left">Date</th>
                    <th className="px-3 py-2 text-left">Txn / Invoice Ref</th>
                    <th className="px-3 py-2 text-left">Category</th>
                    <th className="px-3 py-2 text-right">Amount</th>
                    <th className="px-3 py-2 text-left">Currency</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-border-default">
                  {preview.rows.map((r) => (
                    <tr key={r.source_row_number} className="hover:bg-surface-subtle/40">
                      <td className="px-3 py-2 font-mono">{r.source_row_number}</td>
                      <td className="px-3 py-2 font-mono max-w-[140px] truncate" title={r.grant_id}>
                        {r.grant_id || '—'}
                      </td>
                      <td className="px-3 py-2 font-mono max-w-[140px] truncate" title={r.project_id}>
                        {r.project_id || '—'}
                      </td>
                      <td className="px-3 py-2">{r.expense_date || '—'}</td>
                      <td className="px-3 py-2">
                        <span className="font-medium">{r.transaction_reference || '—'}</span>
                        {r.invoice_reference && (
                          <span className="block text-[11px] text-text-muted">
                            Inv: {r.invoice_reference}
                          </span>
                        )}
                      </td>
                      <td className="px-3 py-2">{r.category || '—'}</td>
                      <td className="px-3 py-2 text-right font-tabular">{r.amount || '—'}</td>
                      <td className="px-3 py-2">{r.currency || '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            {preview.meta.total_pages > 1 && (
              <Pagination
                page={preview.meta.page}
                pageSize={preview.meta.page_size}
                totalPages={preview.meta.total_pages}
                total={preview.meta.total}
                onPageChange={(p) => void openBatch(activeBatch.id, p, 2)}
              />
            )}

            <div className="flex flex-wrap justify-between gap-2 pt-2">
              {canWrite && (
                <Button variant="secondary" onClick={resetWizard}>
                  ← Upload Different CSV
                </Button>
              )}
              {canWrite && (
                <Button
                  variant="primary"
                  isLoading={validating}
                  onClick={() => void handleValidate()}
                >
                  Run Strict Row Validation →
                </Button>
              )}
            </div>
          </div>
        </Card>
      )}

      {/* Step C: Validate */}
      {activeBatch && activeStep === 3 && (
        <Card
          title={`Step 3 — Validation Report: ${activeBatch.original_filename}`}
          subtitle={`Batch ID: ${activeBatch.id} · Status: ${activeBatch.status.toUpperCase()}`}
        >
          <div className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-4 gap-4">
              <div className="p-4 rounded-lg border border-border-default bg-surface-subtle">
                <p className="text-xs font-semibold text-text-muted uppercase">Total Rows</p>
                <p className="text-h2 font-semibold text-text-primary mt-1">
                  {activeBatch.total_rows ?? 0}
                </p>
              </div>
              <div className="p-4 rounded-lg border border-success/40 bg-green-50">
                <p className="text-xs font-semibold text-success uppercase">Valid Rows</p>
                <p className="text-h2 font-semibold text-success mt-1">
                  {activeBatch.valid_rows ?? 0}
                </p>
              </div>
              <div
                className={`p-4 rounded-lg border ${
                  (activeBatch.invalid_rows ?? 0) > 0
                    ? 'border-danger/40 bg-red-50'
                    : 'border-border-default bg-surface-subtle'
                }`}
              >
                <p className="text-xs font-semibold text-text-muted uppercase">Invalid Rows</p>
                <p
                  className={`text-h2 font-semibold mt-1 ${
                    (activeBatch.invalid_rows ?? 0) > 0 ? 'text-danger' : 'text-text-primary'
                  }`}
                >
                  {activeBatch.invalid_rows ?? 0}
                </p>
              </div>
              <div className="p-4 rounded-lg border border-border-default bg-surface-subtle">
                <p className="text-xs font-semibold text-text-muted uppercase">Total Errors</p>
                <p className="text-h2 font-semibold text-text-primary mt-1">
                  {activeBatch.total_error_count}
                </p>
              </div>
            </div>

            {activeBatch.validation_errors.length > 0 ? (
              <div className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="text-sm font-semibold text-danger">
                    Commit blocked: fix the validation errors below in your source CSV and upload a new file.
                  </p>
                  <Button
                    size="sm"
                    variant="secondary"
                    isLoading={exportingErrors}
                    onClick={() => void handleExportErrors()}
                  >
                    Download Error Report (CSV)
                  </Button>
                </div>

                {activeBatch.errors_truncated && (
                  <Alert
                    variant="warning"
                    message={`Showing the first ${activeBatch.validation_errors.length} of ${activeBatch.total_error_count} validation errors.`}
                  />
                )}

                <div className="overflow-x-auto border border-danger/30 rounded-md max-h-96 overflow-y-auto">
                  <table className="min-w-full text-xs">
                    <thead className="bg-red-50 text-danger sticky top-0">
                      <tr>
                        <th className="px-3 py-2 text-left">Row #</th>
                        <th className="px-3 py-2 text-left">Field</th>
                        <th className="px-3 py-2 text-left">Error Code</th>
                        <th className="px-3 py-2 text-left">Message</th>
                        <th className="px-3 py-2 text-right">Guidance</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border-default bg-surface-card">
                      {activeBatch.validation_errors.map((err, idx) => (
                        <tr key={`${err.row_number}-${err.field}-${idx}`}>
                          <td className="px-3 py-2 font-mono">{err.row_number}</td>
                          <td className="px-3 py-2 font-mono">{err.field}</td>
                          <td className="px-3 py-2 font-mono text-danger">{err.code}</td>
                          <td className="px-3 py-2">{err.message}</td>
                          <td className="px-3 py-2 text-right">
                            <Button
                              size="sm"
                              variant="tertiary"
                              isLoading={explainingErrIdx === idx}
                              onClick={() => {
                                setExplainingErrIdx(idx)
                                void explainmyalertApi
                                  .explainValidation(orgId, {
                                    error_code: err.code,
                                    message: err.message,
                                    field_name: err.field || null,
                                    source_row_number: err.row_number || null,
                                  })
                                  .then((res) => setValidationExplanation(res.data))
                                  .catch(() => setValidationExplanation(null))
                                  .finally(() => setExplainingErrIdx(null))
                              }}
                            >
                              Explain
                            </Button>
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {validationExplanation && (
                  <div className="p-3.5 rounded-md border border-border-default bg-surface-subtle/50 text-xs space-y-1.5">
                    <div className="flex items-center justify-between gap-2">
                      <span className="font-semibold text-text-primary">
                        ExplainMyAlert Validation Guidance ({validationExplanation.rule_code} · {validationExplanation.error_code})
                      </span>
                      <Button size="sm" variant="tertiary" onClick={() => setValidationExplanation(null)}>
                        Dismiss
                      </Button>
                    </div>
                    <p className="text-text-primary">{validationExplanation.summary}</p>
                    <p className="text-text-secondary">{validationExplanation.reason_for_rejection}</p>
                    {validationExplanation.remediation_steps.length > 0 && (
                      <ul className="list-disc pl-4 text-text-secondary space-y-0.5">
                        {validationExplanation.remediation_steps.map((step, i) => (
                          <li key={i}>{step}</li>
                        ))}
                      </ul>
                    )}
                    <p className="text-[11px] text-text-muted">{validationExplanation.disclaimer}</p>
                  </div>
                )}
              </div>
            ) : activeBatch.status === 'validated' ? (
              <Alert
                variant="success"
                message="All rows passed validation with zero errors. Proceed to Review & Commit."
              />
            ) : (
              <Alert
                variant="warning"
                message="Validation has not passed yet. Run validation before committing."
              />
            )}

            <div className="flex flex-wrap justify-between gap-2 pt-2">
              <div className="flex gap-2">
                {preview && (
                  <Button variant="tertiary" onClick={() => setActiveStep(2)}>
                    ← Back to Preview
                  </Button>
                )}
                {canWrite && (
                  <Button variant="secondary" onClick={resetWizard}>
                    Upload Corrected CSV
                  </Button>
                )}
              </div>
              {canWrite && (
                <div className="flex gap-2">
                  <Button
                    variant="secondary"
                    isLoading={validating}
                    onClick={() => void handleValidate()}
                  >
                    Re-Validate
                  </Button>
                  <Button
                    variant="primary"
                    disabled={activeBatch.status !== 'validated' || (activeBatch.invalid_rows ?? 0) > 0}
                    onClick={() => setActiveStep(4)}
                  >
                    Continue to Review &amp; Commit →
                  </Button>
                </div>
              )}
            </div>
          </div>
        </Card>
      )}

      {/* Step D: Review & Commit */}
      {canWrite && activeBatch && activeStep === 4 && (
        <Card
          title="Step 4 — Review Summary & Confirm Atomic Commit"
          subtitle={`Batch ID: ${activeBatch.id} · File: ${activeBatch.original_filename}`}
        >
          <div className="space-y-4">
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <FinancialMetricTile
                label="Rows Ready to Commit"
                countValue={activeBatch.valid_rows ?? 0}
                subtitle={`${activeBatch.valid_rows ?? 0} validated expenditure rows`}
                emphasis="primary"
              />
              <FinancialMetricTile
                label="Batch Import Total"
                amount={validationSummary?.total_valid_amount ?? null}
                subtitle="Exact INR sum across validated rows"
                emphasis="info"
              />
              <FinancialMetricTile
                label="Current Org Recognized Spend"
                amount={orgSummary?.recognized_expenditure ?? null}
                subtitle="Before committing this CSV batch"
              />
            </div>

            <Alert
              variant="info"
              message="Policy D-P9-01: Committed CSV rows are saved with status 'posted' and immediately included in recognized expenditure. Future adjustments must use immutable historical corrections."
            />

            <label className="flex items-start gap-3 p-4 rounded-lg border border-border-default bg-surface-subtle cursor-pointer">
              <input
                type="checkbox"
                checked={confirmChecked}
                onChange={(e) => setConfirmChecked(e.target.checked)}
                className="mt-1 h-4 w-4 rounded border-border-default text-brand-primary focus:ring-brand-primary"
              />
              <span className="text-sm text-text-primary">
                I confirm that I have reviewed all {activeBatch.valid_rows ?? 0} validated rows and
                authorize committing them atomically as <strong>posted</strong> expenditures for this
                organization.
              </span>
            </label>

            <div className="flex flex-wrap justify-between gap-2 pt-2">
              <Button variant="secondary" disabled={committing} onClick={() => setActiveStep(3)}>
                ← Back to Validation
              </Button>
              <Button
                variant="primary"
                disabled={!confirmChecked || committing || activeBatch.status !== 'validated'}
                isLoading={committing}
                onClick={() => void handleCommit()}
              >
                Confirm &amp; Commit Batch
              </Button>
            </div>
          </div>
        </Card>
      )}

      {/* Step E: Results */}
      {activeBatch && activeStep === 5 && (
        <Card
          title="Step 5 — Import Committed"
          subtitle={`Batch ID: ${activeBatch.id} · Committed ${
            activeBatch.committed_at
              ? new Date(activeBatch.committed_at).toLocaleString('en-IN')
              : '—'
          }`}
        >
          <div className="space-y-4">
            <Alert
              variant="success"
              message={`Import batch ${activeBatch.original_filename} is COMMITTED with ${
                commitResult?.committed_count ?? activeBatch.committed_expenditure_count
              } persisted expenditure records.`}
            />

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <FinancialMetricTile
                label="Updated Recognized Spend"
                amount={orgSummary?.recognized_expenditure ?? null}
                subtitle="Includes newly committed CSV expenditures"
                emphasis="primary"
              />
              <FinancialMetricTile
                label="Remaining Grant Award"
                amount={orgSummary?.remaining_award ?? null}
                subtitle="Awarded minus recognized expenditure"
              />
              <FinancialMetricTile
                label="Remaining Received Funds"
                amount={orgSummary?.remaining_received_funds ?? null}
                subtitle="Actual received minus recognized expenditure"
              />
            </div>

            <div className="flex flex-wrap gap-3 pt-2">
              <Link to={`${basePath}/expenditures`}>
                <Button variant="primary">View Imported Expenditures →</Button>
              </Link>
              {canWrite && (
                <Button variant="secondary" onClick={resetWizard}>
                  Import Another CSV
                </Button>
              )}
            </div>
          </div>
        </Card>
      )}

      <UniversalIngestionPanel
        orgId={orgId}
        canWrite={canWrite}
        onCommitted={() => void loadHistory(1)}
      />

      {/* Import History */}
      <Card
        title="Import History"
        subtitle="Audit-ready record of uploaded CSV batches (private source CSVs remain concealed)"
        headerAction={
          <select
            aria-label="Filter import history by status"
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-md border border-border-default bg-surface-card px-2.5 py-1.5 text-xs text-text-primary"
          >
            <option value="">All statuses</option>
            <option value="uploaded">Uploaded</option>
            <option value="validated">Validated</option>
            <option value="committed">Committed</option>
            <option value="failed">Failed</option>
          </select>
        }
      >
        {historyLoading ? (
          <LoadingSkeleton className="h-24 w-full" />
        ) : history.length === 0 ? (
          <EmptyState
            title="No CSV import batches yet"
            description="Upload a UTF-8 CSV expenditure file above to preview and validate records."
          />
        ) : (
          <div className="space-y-4">
            <DataTable
              columns={historyColumns}
              rows={history}
              keyExtractor={(b) => b.id}
              caption="Organization CSV Import Batches"
            />
            {historyMeta.total_pages > 1 && (
              <Pagination
                page={historyMeta.page}
                pageSize={historyMeta.page_size}
                totalPages={historyMeta.total_pages}
                total={historyMeta.total}
                onPageChange={(p) => void loadHistory(p)}
              />
            )}
          </div>
        )}
      </Card>
    </div>
  )
}
