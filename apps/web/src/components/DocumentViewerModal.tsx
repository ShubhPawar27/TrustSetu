import { useEffect, useState } from 'react'
import { documentsApi, formatBytes, type DocumentVersionDto } from '@/lib/api'
import { Alert } from './Alert'
import { Badge } from './Badge'
import { Button } from './Button'
import { Modal } from './Modal'

interface DocumentViewerModalProps {
  isOpen: boolean
  onClose: () => void
  orgId: string
  documentId: string
  documentTitle: string
  version: DocumentVersionDto | null
}

export function getScanStatusMeta(scanStatus: string): {
  label: string
  variant: 'default' | 'success' | 'warning' | 'danger' | 'info'
} {
  switch (scanStatus) {
    case 'clean':
      return { label: 'Malware scan: Clean', variant: 'success' }
    case 'not_scanned':
      return { label: 'Not malware-scanned (local policy)', variant: 'warning' }
    case 'infected':
      return { label: 'Quarantined (malware detected)', variant: 'danger' }
    case 'scan_failed':
      return { label: 'Scan failed (blocked)', variant: 'danger' }
    case 'pending':
      return { label: 'Scan pending', variant: 'info' }
    default:
      return { label: scanStatus, variant: 'default' }
  }
}

export async function triggerAuthorizedDownload(
  orgId: string,
  documentId: string,
  version: DocumentVersionDto
): Promise<void> {
  const { blob } = await documentsApi.fetchBlob(orgId, documentId, version.id, 'attachment')
  const url = URL.createObjectURL(blob)
  try {
    const a = document.createElement('a')
    a.href = url
    a.download = version.original_filename
    document.body.appendChild(a)
    a.click()
    a.remove()
  } finally {
    URL.revokeObjectURL(url)
  }
}

export function DocumentViewerModal({
  isOpen,
  onClose,
  orgId,
  documentId,
  documentTitle,
  version,
}: DocumentViewerModalProps) {
  const [blobUrl, setBlobUrl] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [downloading, setDownloading] = useState(false)

  useEffect(() => {
    if (!isOpen || !version) {
      setBlobUrl(null)
      setError(null)
      return
    }

    let cancelled = false
    let activeObjectUrl: string | null = null

    const loadPreview = async () => {
      setLoading(true)
      setError(null)
      try {
        const { blob } = await documentsApi.fetchBlob(orgId, documentId, version.id, 'inline')
        if (cancelled) return
        activeObjectUrl = URL.createObjectURL(blob)
        setBlobUrl(activeObjectUrl)
      } catch (err: unknown) {
        if (cancelled) return
        const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
          ?.data?.error?.message
        setError(apiErr || 'Unable to load private document preview. Check permissions or retry.')
      } finally {
        if (!cancelled) setLoading(false)
      }
    }

    void loadPreview()

    return () => {
      cancelled = true
      if (activeObjectUrl) {
        URL.revokeObjectURL(activeObjectUrl)
      }
    }
  }, [isOpen, orgId, documentId, version?.id])

  const handleDownload = async () => {
    if (!version) return
    setDownloading(true)
    setError(null)
    try {
      await triggerAuthorizedDownload(orgId, documentId, version)
    } catch (err: unknown) {
      const apiErr = (err as { response?: { data?: { error?: { message?: string } } } })?.response
        ?.data?.error?.message
      setError(apiErr || 'Failed to download private document version.')
    } finally {
      setDownloading(false)
    }
  }

  const scanMeta = version ? getScanStatusMeta(version.scan_status) : null

  return (
    <Modal
      isOpen={isOpen}
      onClose={onClose}
      title={documentTitle || 'Document Preview'}
      description={
        version
          ? `Version v${version.version_number} · ${version.original_filename} · ${formatBytes(version.size_bytes)}`
          : undefined
      }
      maxWidthClass="max-w-4xl"
    >
      {version && (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 p-3 rounded-lg bg-surface-subtle border border-border-default">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <Badge label={`v${version.version_number}`} variant="info" />
                <Badge label={version.mime_type} variant="default" />
                {scanMeta && <Badge label={scanMeta.label} variant={scanMeta.variant} />}
              </div>
              <p className="text-[11px] font-mono text-text-muted break-all">
                SHA-256: {version.sha256_checksum}{' '}
                <span className="font-sans">(integrity metadata only — not proof of authenticity)</span>
              </p>
            </div>
            <Button
              variant="primary"
              size="sm"
              onClick={handleDownload}
              isLoading={downloading}
              loadingText="Downloading..."
            >
              Download File
            </Button>
          </div>

          {error && <Alert variant="danger" message={error} />}

          {loading && (
            <div className="h-[55vh] flex items-center justify-center rounded-lg border border-border-default bg-surface-subtle">
              <p className="text-sm text-text-secondary">Fetching authorized private document...</p>
            </div>
          )}

          {!loading && !error && blobUrl && (
            <div className="rounded-lg border border-border-default bg-surface-page overflow-hidden">
              {version.mime_type === 'application/pdf' ? (
                <iframe
                  title={`PDF preview of ${version.original_filename}`}
                  src={blobUrl}
                  className="w-full h-[65vh] border-0"
                />
              ) : (
                <div className="p-4 flex justify-center max-h-[65vh] overflow-auto">
                  <img
                    src={blobUrl}
                    alt={`${documentTitle} (v${version.version_number})`}
                    className="max-w-full h-auto rounded shadow-sm object-contain"
                  />
                </div>
              )}
            </div>
          )}
        </div>
      )}
    </Modal>
  )
}
