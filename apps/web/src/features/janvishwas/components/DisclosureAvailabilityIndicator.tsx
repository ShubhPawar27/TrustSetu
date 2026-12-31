import type { PublicSnapshotItemView } from '@/features/janvishwas/types'
import { formatINR } from '@/lib/permissions'
import { SourceStatusLabel } from './SourceStatusLabel'

export function DisclosureAvailabilityIndicator({
  indicators,
}: {
  indicators: PublicSnapshotItemView[]
}) {
  if (indicators.length === 0) {
    return (
      <p className="text-sm text-text-muted">
        No descriptive transparency indicators published in this snapshot.
      </p>
    )
  }

  return (
    <dl className="grid grid-cols-1 md:grid-cols-2 gap-3">
      {indicators.map((ind, idx) => (
        <div
          key={idx}
          className="rounded-lg border border-border-default bg-surface-subtle/50 p-3.5 space-y-1.5"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <dt className="text-xs font-semibold text-text-primary">{ind.label}</dt>
            <SourceStatusLabel status={ind.source_status} />
          </div>
          <dd className="text-sm text-text-secondary">
            {ind.amount_value != null
              ? formatINR(ind.amount_value)
              : ind.text_value ?? 'Not available'}
          </dd>
          <p className="text-[11px] text-text-muted">
            {ind.source_name} · Recorded: {ind.source_date}
          </p>
        </div>
      ))}
    </dl>
  )
}
