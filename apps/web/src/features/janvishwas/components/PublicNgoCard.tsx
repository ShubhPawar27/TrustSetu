import { Link } from 'react-router-dom'
import type { PublicNgoSummary } from '@/features/janvishwas/types'
import { PublicationTimestamp } from './PublicationTimestamp'
import { ReportingPeriodLabel } from './ReportingPeriodLabel'

export function PublicNgoCard({ ngo }: { ngo: PublicNgoSummary }) {
  return (
    <article className="bg-surface-card rounded-lg border border-border-default p-5 hover:border-brand-primary/50 transition-colors">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="text-h4 font-semibold text-text-primary">
            <Link
              to={`/ngos/${ngo.organization_id}`}
              className="hover:text-brand-primary hover:underline focus-visible:underline"
            >
              {ngo.public_name}
            </Link>
          </h2>
          <p className="mt-1 text-sm text-text-secondary">
            {ngo.public_state} · {ngo.public_district} · {ngo.public_sector}
          </p>
        </div>

        <Link
          to={`/ngos/${ngo.organization_id}`}
          aria-label={`View transparency profile for ${ngo.public_name}`}
          className="inline-flex items-center min-h-11 px-3 py-1.5 rounded-md border border-brand-primary/40 bg-brand-soft/40 text-xs font-medium text-brand-primary hover:bg-brand-soft transition-colors shrink-0"
        >
          View transparency profile
        </Link>
      </div>

      {ngo.public_description && (
        <p className="mt-2.5 text-sm text-text-secondary line-clamp-2">{ngo.public_description}</p>
      )}

      <div className="mt-3 pt-3 border-t border-border-default flex flex-wrap items-center justify-between gap-2">
        <ReportingPeriodLabel
          startDate={ngo.reporting_period_start}
          endDate={ngo.reporting_period_end}
        />
        <PublicationTimestamp publishedAt={ngo.published_at} />
      </div>
    </article>
  )
}
