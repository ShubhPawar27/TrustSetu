interface ErrorPanelProps {
  message?: string
  code?: string
  onRetry?: () => void
}
export function ErrorPanel({ message, code, onRetry }: ErrorPanelProps) {
  return (
    <div className="break-words rounded-lg bg-red-50 border border-danger/20 p-4" role="alert" aria-live="assertive">
      <p className="text-sm font-medium text-danger">Something went wrong</p>
      {message && <p className="mt-1 text-sm text-danger">{message}</p>}
      {code && <p className="mt-1 text-xs text-text-muted font-mono">{code}</p>}
      {onRetry && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-3 min-h-11 px-4 py-2 rounded border border-danger/30 bg-white text-xs font-medium text-danger hover:bg-red-50"
        >
          Retry
        </button>
      )}
    </div>
  )
}
