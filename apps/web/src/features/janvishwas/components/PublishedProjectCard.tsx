import type { PublicSnapshotItemView } from '@/features/janvishwas/types'
import { formatINR } from '@/lib/permissions'
import { SourceStatusLabel } from './SourceStatusLabel'

export function PublishedProjectCard({
  project,
  sector,
  geography,
  periodLabel,
}: {
  project: PublicSnapshotItemView
  sector: string
  geography: string
  periodLabel: string
}) {
  return (
    <article className="rounded-lg border border-border-default bg-surface-card p-4 space-y-2">
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div>
          <h3 className="text-h4 font-semibold text-text-primary">{project.label}</h3>
          <p className="text-xs text-text-secondary mt-0.5">
            {sector} · {geography} · Period: {periodLabel}
          </p>
        </div>
        {project.amount_value != null && (
          <span className="text-sm font-semibold font-tabular text-text-primary">
            {formatINR(project.amount_value)}
          </span>
        )}
      </div>

      {project.text_value && (
        <p className="text-sm text-text-primary whitespace-pre-line">{project.text_value}</p>
      )}

      <div className="pt-2 border-t border-border-default flex flex-wrap items-center gap-2 text-xs text-text-muted">
        <SourceStatusLabel status={project.source_status} />
        <span>Source: {project.source_name}</span>
        <span>· Observed: {project.source_date}</span>
      </div>
    </article>
  )
}
