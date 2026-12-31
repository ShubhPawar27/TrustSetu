import { type PublicNgoDetail, type PublicSnapshotItemView } from '@/lib/api'
import { formatINR } from '@/lib/permissions'
import { SourceBadge } from '@/components/SourceBadge'

function PreviewItemRow({ item }: { item: PublicSnapshotItemView }) {
  return (
    <div className="flex items-start justify-between gap-4 py-2.5 border-b border-border-default last:border-0">
      <div className="min-w-0">
        <p className="text-sm font-medium text-text-primary">{item.label}</p>
        <div className="mt-1 flex flex-wrap items-center gap-2 text-xs text-text-muted">
          <SourceBadge status={item.source_status} />
          <span>Source: {item.source_name}</span>
          <span>Date: {item.source_date}</span>
          {item.source_url && (
            <a
              href={item.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="text-brand-primary underline hover:no-underline"
            >
              Reference
            </a>
          )}
        </div>
        {item.text_value && (
          <p className="mt-1 text-sm text-text-secondary whitespace-pre-line">{item.text_value}</p>
        )}
      </div>
      <div className="text-right font-tabular shrink-0">
        {item.amount_value != null ? (
          <span className="text-sm font-semibold text-text-primary">
            {formatINR(item.amount_value)}
          </span>
        ) : item.text_value == null ? (
          <span className="text-sm text-text-muted italic">Not available</span>
        ) : null}
      </div>
    </div>
  )
}

export function PublicSnapshotPreview({
  preview,
  bannerText,
}: {
  preview: PublicNgoDetail
  bannerText?: string
}) {
  const registrations = preview.registrations ?? []
  const sources = preview.sources ?? []
  const otherIndicators = preview.transparency_indicators.filter(
    (item) =>
      item.item_type !== 'registration_reference' && item.item_type !== 'fcra_reference'
  )

  return (
    <div className="space-y-5">
      {bannerText && (
        <div className="rounded-md border border-brand-primary/30 bg-brand-soft/40 px-4 py-2.5 text-xs text-text-primary">
          {bannerText}
        </div>
      )}

      {/* Header matching JANVISHWAS public NGO profile */}
      <div className="rounded-lg border border-border-default bg-surface-card p-5">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h3 className="text-h2 font-semibold text-text-primary">
              {preview.organization.public_name}
            </h3>
            <p className="mt-1 text-sm text-text-secondary">
              {preview.organization.public_state} · {preview.organization.public_district} ·{' '}
              {preview.organization.public_sector}
            </p>
          </div>
          <span className="rounded bg-surface-subtle px-2.5 py-1 text-xs font-medium text-text-secondary">
            Snapshot v{preview.publication.version_number}
          </span>
        </div>

        {preview.organization.public_description && (
          <p className="mt-3 text-sm text-text-primary whitespace-pre-line">
            {preview.organization.public_description}
          </p>
        )}

        <div className="mt-3 flex flex-wrap gap-4 text-xs text-text-muted">
          <span>
            Published:{' '}
            {preview.publication.published_at
              ? new Date(preview.publication.published_at).toLocaleDateString('en-IN', {
                  day: 'numeric',
                  month: 'long',
                  year: 'numeric',
                })
              : 'Pending publication approval'}
          </span>
          {preview.publication.reporting_period_start && (
            <span>
              Reporting period: {preview.publication.reporting_period_start} to{' '}
              {preview.publication.reporting_period_end ?? 'present'}
            </span>
          )}
        </div>

        <div className="mt-3 rounded bg-surface-subtle p-3 text-xs text-text-muted">
          <strong>Public Notice:</strong> Information shown here is derived strictly from this
          disclosure snapshot. Source and verification status are displayed per item. This is not an
          official government certification or trustworthiness rating.
        </div>
      </div>

      {/* Funding */}
      {preview.funding.length > 0 && (
        <section className="rounded-lg border border-border-default bg-surface-card p-5">
          <h4 className="text-h3 font-semibold text-text-primary mb-2">Reported Funding</h4>
          <div>
            {preview.funding.map((item, idx) => (
              <PreviewItemRow key={`${item.item_type}-${idx}`} item={item} />
            ))}
          </div>
        </section>
      )}

      {/* Expenditure */}
      {preview.expenditure.length > 0 && (
        <section className="rounded-lg border border-border-default bg-surface-card p-5">
          <h4 className="text-h3 font-semibold text-text-primary mb-2">Reported Expenditure</h4>
          <div>
            {preview.expenditure.map((item, idx) => (
              <PreviewItemRow key={`${item.item_type}-${idx}`} item={item} />
            ))}
          </div>
        </section>
      )}

      {/* Projects */}
      {preview.projects.length > 0 && (
        <section className="rounded-lg border border-border-default bg-surface-card p-5">
          <h4 className="text-h3 font-semibold text-text-primary mb-2">Project Summaries</h4>
          <div>
            {preview.projects.map((item, idx) => (
              <PreviewItemRow key={`${item.item_type}-${idx}`} item={item} />
            ))}
          </div>
        </section>
      )}

      {/* Registrations & Transparency Indicators */}
      {(registrations.length > 0 || otherIndicators.length > 0) && (
        <section className="rounded-lg border border-border-default bg-surface-card p-5">
          <h4 className="text-h3 font-semibold text-text-primary mb-2">
            Registrations &amp; Transparency Indicators
          </h4>
          <div>
            {[...registrations, ...otherIndicators].map((item, idx) => (
              <PreviewItemRow key={`${item.item_type}-${idx}`} item={item} />
            ))}
          </div>
        </section>
      )}

      {/* Sources Summary */}
      {sources.length > 0 && (
        <section className="rounded-lg border border-border-default bg-surface-card p-5">
          <h4 className="text-h3 font-semibold text-text-primary mb-2">Attributed Public Sources</h4>
          <ul className="space-y-2 text-xs text-text-secondary">
            {sources.map((src, idx) => (
              <li key={idx} className="flex flex-wrap items-center gap-2">
                <SourceBadge status={src.source_status} />
                <span className="font-medium text-text-primary">{src.source_name}</span>
                <span className="text-text-muted">({src.source_date})</span>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  )
}
