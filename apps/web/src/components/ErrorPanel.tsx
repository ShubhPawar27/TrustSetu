interface ErrorPanelProps {
  message?: string
  code?: string
}
export function ErrorPanel({ message, code }: ErrorPanelProps) {
  return (
    <div className="rounded-lg bg-red-50 border border-danger/20 p-4" role="alert" aria-live="assertive">
      <p className="text-sm font-medium text-danger">Something went wrong</p>
      {message && <p className="mt-1 text-sm text-danger/80">{message}</p>}
      {code && <p className="mt-1 text-xs text-text-muted font-mono">{code}</p>}
    </div>
  )
}
