export function LoadingPage() {
  return (
    <div className="min-h-screen flex items-center justify-center bg-surface-page" aria-label="Loading">
      <div className="text-center">
        <div className="inline-block w-8 h-8 border-4 border-brand-primary border-t-transparent rounded-full animate-spin" role="status" />
        <p className="mt-3 text-sm text-text-muted">Loading…</p>
      </div>
    </div>
  )
}
