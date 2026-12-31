import { useId, useRef, useState, type DragEvent } from 'react'
import { formatBytes } from '@/lib/api'
import { Button } from './Button'

const ALLOWED_EXTENSIONS = ['.pdf', '.jpg', '.jpeg', '.png']
const MAX_CLIENT_BYTES = 10 * 1024 * 1024 // 10 MB default server limit

interface FileUploadProps {
  label?: string
  file: File | null
  onFileSelect: (file: File | null) => void
  onValidationError?: (message: string | null) => void
  uploadProgress?: number | null
  isUploading?: boolean
  disabled?: boolean
  error?: string | null
  hint?: string
  maxSizeBytes?: number
}

export function FileUpload({
  label = 'Evidence File (PDF, JPG, JPEG, PNG)',
  file,
  onFileSelect,
  onValidationError,
  uploadProgress = null,
  isUploading = false,
  disabled = false,
  error = null,
  hint = 'Accepted formats: PDF, JPG, JPEG, PNG · Maximum size: 10 MB · Files are stored privately.',
  maxSizeBytes = MAX_CLIENT_BYTES,
}: FileUploadProps) {
  const inputId = useId()
  const inputRef = useRef<HTMLInputElement | null>(null)
  const [isDragging, setIsDragging] = useState(false)
  const [localError, setLocalError] = useState<string | null>(null)

  const validateAndAccept = (candidate: File | null) => {
    if (!candidate) {
      setLocalError(null)
      onValidationError?.(null)
      onFileSelect(null)
      return
    }
    const lowerName = candidate.name.toLowerCase()
    const hasAllowedExt = ALLOWED_EXTENSIONS.some((ext) => lowerName.endsWith(ext))
    if (!hasAllowedExt) {
      const msg = 'Unsupported file extension. Only PDF, JPG, JPEG, or PNG files are accepted.'
      setLocalError(msg)
      onValidationError?.(msg)
      onFileSelect(null)
      return
    }
    if (candidate.size === 0) {
      const msg = 'Selected file is empty (0 bytes).'
      setLocalError(msg)
      onValidationError?.(msg)
      onFileSelect(null)
      return
    }
    if (candidate.size > maxSizeBytes) {
      const msg = `File exceeds maximum allowed size of ${formatBytes(maxSizeBytes)}.`
      setLocalError(msg)
      onValidationError?.(msg)
      onFileSelect(null)
      return
    }
    setLocalError(null)
    onValidationError?.(null)
    onFileSelect(candidate)
  }

  const handleDrop = (e: DragEvent<HTMLDivElement>) => {
    e.preventDefault()
    e.stopPropagation()
    setIsDragging(false)
    if (disabled || isUploading) return
    const dropped = e.dataTransfer.files?.[0] ?? null
    validateAndAccept(dropped)
  }

  const displayError = error || localError

  return (
    <div>
      <label htmlFor={inputId} className="block text-sm font-medium text-text-primary mb-1">
        {label} <span aria-hidden="true" className="text-danger">*</span>
      </label>

      <div
        onDragOver={(e) => {
          e.preventDefault()
          if (!disabled && !isUploading) setIsDragging(true)
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
        className={`rounded-lg border-2 border-dashed p-5 text-center transition-colors ${
          isDragging
            ? 'border-brand-primary bg-brand-soft/40'
            : displayError
              ? 'border-danger bg-red-50/40'
              : 'border-border-default bg-surface-subtle/40'
        }`}
      >
        <input
          ref={inputRef}
          id={inputId}
          type="file"
          accept=".pdf,.jpg,.jpeg,.png,application/pdf,image/jpeg,image/png"
          disabled={disabled || isUploading}
          onChange={(e) => validateAndAccept(e.target.files?.[0] ?? null)}
          className="sr-only"
          aria-describedby={displayError ? `${inputId}-error` : `${inputId}-hint`}
        />

        {file ? (
          <div className="space-y-2">
            <p className="text-sm font-semibold text-text-primary break-all">{file.name}</p>
            <p className="text-xs text-text-secondary">
              {formatBytes(file.size)} · {file.type || 'Detected by signature on upload'}
            </p>
            {!isUploading && (
              <div className="flex items-center justify-center gap-2 pt-1">
                <Button
                  type="button"
                  size="sm"
                  variant="secondary"
                  onClick={() => inputRef.current?.click()}
                  disabled={disabled}
                >
                  Choose Different File
                </Button>
                <Button
                  type="button"
                  size="sm"
                  variant="tertiary"
                  onClick={() => {
                    if (inputRef.current) inputRef.current.value = ''
                    validateAndAccept(null)
                  }}
                  disabled={disabled}
                >
                  Clear
                </Button>
              </div>
            )}
          </div>
        ) : (
          <div className="space-y-2">
            <p className="text-sm text-text-secondary">
              Drag and drop a PDF, JPG, or PNG file here, or select from your computer.
            </p>
            <Button
              type="button"
              size="sm"
              variant="secondary"
              onClick={() => inputRef.current?.click()}
              disabled={disabled || isUploading}
            >
              Browse Files
            </Button>
          </div>
        )}

        {isUploading && uploadProgress !== null && (
          <div className="mt-4 space-y-1 text-left">
            <div className="flex justify-between text-xs text-text-secondary">
              <span>Uploading and validating...</span>
              <span>{uploadProgress}%</span>
            </div>
            <div
              role="progressbar"
              aria-valuemin={0}
              aria-valuemax={100}
              aria-valuenow={uploadProgress}
              className="w-full h-2 bg-border-default rounded-full overflow-hidden"
            >
              <div
                className="h-full bg-brand-primary transition-all duration-150"
                style={{ width: `${uploadProgress}%` }}
              />
            </div>
          </div>
        )}
      </div>

      {hint && !displayError && (
        <p id={`${inputId}-hint`} className="mt-1 text-xs text-text-muted">
          {hint}
        </p>
      )}
      {displayError && (
        <p id={`${inputId}-error`} role="alert" className="mt-1 text-xs text-danger font-medium">
          {displayError}
        </p>
      )}
    </div>
  )
}
