export function PublicErrorState({
  error,
  fallbackMessage = 'Could not load published NGO information right now.',
  onRetry,
}: {
  error?: any
  fallbackMessage?: string
  onRetry?: () => void
}) {
  const status = error?.response?.status
  const apiMessage = error?.response?.data?.error?.message
  const retryAfter = error?.response?.headers?.['retry-after']

  let title = 'Unable to load disclosure data'
  let detail = apiMessage || fallbackMessage

  if (status === 429) {
    title = 'Rate limit reached'
    detail = retryAfter
      ? `Too many public portal requests from this network. Please retry after ${retryAfter} seconds.`
      : 'Too many public portal requests from this network. Please wait briefly and try again.'
  } else if (status === 404) {
    title = 'Published NGO profile unavailable'
    detail =
      'No active approved public disclosure exists for this identifier. Drafts, unpublished records, and retracted snapshots are never shown publicly.'
  } else if (status === 422) {
    title = 'Invalid search filter input'
    detail = apiMessage || 'Please check your search filters and try again.'
  }

  return (
    <div
      className="rounded-lg border border-danger/30 bg-red-50 p-5"
      role="alert"
      aria-live="assertive"
    >
      <h2 className="text-h4 font-semibold text-danger">{title}</h2>
      <p className="mt-1 text-sm text-text-primary">{detail}</p>
      {onRetry && status !== 404 && (
        <button
          type="button"
          onClick={onRetry}
          className="mt-3 px-3 py-1.5 rounded border border-danger/40 bg-white text-xs font-medium text-danger hover:bg-red-50"
        >
          Retry
        </button>
      )}
    </div>
  )
}
