export function PublicationTimestamp({
  publishedAt,
  versionNumber,
}: {
  publishedAt: string
  versionNumber?: number
}) {
  const formatted = publishedAt
    ? new Date(publishedAt).toLocaleDateString('en-IN', {
        day: 'numeric',
        month: 'short',
        year: 'numeric',
      })
    : 'Not available'

  return (
    <span className="inline-flex flex-wrap items-center gap-2 text-xs text-text-secondary">
      <span>
        <span className="font-medium text-text-primary">Published:</span> {formatted}
      </span>
      {versionNumber != null && (
        <span className="rounded bg-surface-subtle px-2 py-0.5 text-[11px] font-medium text-text-primary border border-border-default">
          Snapshot v{versionNumber}
        </span>
      )}
    </span>
  )
}
