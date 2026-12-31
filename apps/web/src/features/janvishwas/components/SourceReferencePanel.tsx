import { SourceStatusLabel } from './SourceStatusLabel'

function isSafeHttpUrl(raw?: string | null): raw is string {
  if (!raw) return false
  return /^https?:\/\//i.test(raw.trim())
}

export function SourceReferencePanel({
  sources,
  publishedAt,
  periodLabel,
}: {
  sources: Array<{
    source_name: string
    source_status: string
    source_date: string
    source_url?: string | null
  }>
  publishedAt: string
  periodLabel: string
}) {
  const pubFormatted = publishedAt
    ? new Date(publishedAt).toLocaleDateString('en-IN', {
        day: 'numeric',
        month: 'short',
        year: 'numeric',
      })
    : 'Not available'

  return (
    <div className="space-y-3">
      <p className="text-xs text-text-secondary">
        Snapshot publication date: <strong>{pubFormatted}</strong> · Reporting period:{' '}
        <strong>{periodLabel}</strong>. Source observation dates below indicate when each
        underlying source record was observed and may precede public disclosure publication.
        Labels distinguish <em>NGO submitted</em>, <em>External source observed</em>,{' '}
        <em>API retrieved</em>, and <em>Reviewed for consistency</em> without implying government
        audit certification.
      </p>

      {sources.length === 0 ? (
        <p className="text-sm text-text-muted">No external or internal source records listed.</p>
      ) : (
        <ul className="divide-y divide-border-default border border-border-default rounded-lg bg-surface-card">
          {sources.map((src, idx) => (
            <li key={idx} className="p-3.5 flex flex-wrap items-center justify-between gap-3">
              <div className="space-y-1">
                <p className="text-sm font-medium text-text-primary">{src.source_name}</p>
                <div className="flex flex-wrap items-center gap-2 text-xs text-text-muted">
                  <SourceStatusLabel status={src.source_status} />
                  <span>Observed: {src.source_date}</span>
                </div>
              </div>
              {isSafeHttpUrl(src.source_url) && (
                <a
                  href={src.source_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-xs font-medium text-link underline hover:no-underline"
                >
                  Open Public Reference ↗
                </a>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  )
}
