import { useParams } from "react-router-dom"
import { useQuery } from "@tanstack/react-query"
import { publicApi } from "@/lib/api"
import { LoadingSkeleton } from "@/components/LoadingSkeleton"
import { ErrorPanel } from "@/components/ErrorPanel"
import { SourceBadge } from "@/components/SourceBadge"
import { formatINR } from "@/lib/permissions"

export function NgoTransparency() {
  const { organizationId } = useParams<{ organizationId: string }>()
  const { data, isLoading, error } = useQuery({
    queryKey: ["public-ngo", organizationId],
    queryFn: () => publicApi.getNgoProfile(organizationId!),
    enabled: !!organizationId,
  })

  if (isLoading) return (
    <div className="max-w-content mx-auto px-4 py-8 space-y-4">
      <LoadingSkeleton className="h-8 w-64" />
      <LoadingSkeleton className="h-48" />
    </div>
  )

  if (error || !data?.data) return (
    <div className="max-w-content mx-auto px-4 py-8">
      <ErrorPanel message="This NGO profile could not be loaded or is not publicly available." />
    </div>
  )

  const profile = data.data

  return (
    <div className="max-w-content mx-auto px-4 py-8">
      {/* Header */}
      <div className="mb-6">
        <h1 className="text-h1 font-semibold text-text-primary">{profile.organization.public_name}</h1>
        <p className="mt-1 text-sm text-text-secondary">
          {profile.organization.public_state} · {profile.organization.public_district} · {profile.organization.public_sector}
        </p>
        {profile.organization.public_description && (
          <p className="mt-2 text-sm text-text-primary">{profile.organization.public_description}</p>
        )}
        <div className="mt-3 flex flex-wrap gap-3 text-xs text-text-muted">
          <span>Published: {new Date(profile.publication.published_at).toLocaleDateString('en-IN', { day: 'numeric', month: 'long', year: 'numeric' })}</span>
          {profile.publication.reporting_period_start && (
            <span>Reporting period: {profile.publication.reporting_period_start} to {profile.publication.reporting_period_end ?? 'present'}</span>
          )}
        </div>
        <div className="mt-2 p-3 bg-surface-subtle rounded text-xs text-text-muted">
          <strong>Note:</strong> Information shown here is derived from approved public disclosures.
          Source and verification status are shown for each item.
          This is not an official government certification.
        </div>
      </div>

      {/* Funding */}
      {profile.funding.length > 0 && (
        <section className="mb-6 bg-surface-card rounded-lg border border-border-default p-5" aria-labelledby="funding-heading">
          <h2 id="funding-heading" className="text-h3 font-semibold text-text-primary mb-3">Reported Funding</h2>
          <div className="space-y-3">
            {profile.funding.map((item, i) => (
              <div key={i} className="flex items-start justify-between gap-4 py-2 border-b border-border-default last:border-0">
                <div>
                  <p className="text-sm font-medium text-text-primary">{item.label}</p>
                  <SourceBadge status={item.source_status} />
                </div>
                <div className="text-right font-tabular">
                  {item.amount_value != null
                    ? <span className="text-sm font-medium text-text-primary">{formatINR(item.amount_value)}</span>
                    : <span className="text-sm text-text-muted italic">Not available</span>
                  }
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Expenditure */}
      {profile.expenditure.length > 0 && (
        <section className="mb-6 bg-surface-card rounded-lg border border-border-default p-5" aria-labelledby="expenditure-heading">
          <h2 id="expenditure-heading" className="text-h3 font-semibold text-text-primary mb-3">Reported Expenditure</h2>
          <div className="space-y-2">
            {profile.expenditure.map((item, i) => (
              <div key={i} className="flex items-start justify-between gap-4 py-2 border-b border-border-default last:border-0">
                <div>
                  <p className="text-sm text-text-primary">{item.label}</p>
                  <SourceBadge status={item.source_status} />
                </div>
                <div className="text-right font-tabular">
                  {item.amount_value != null
                    ? <span className="text-sm font-medium">{formatINR(item.amount_value)}</span>
                    : <span className="text-sm text-text-muted italic">Not available</span>
                  }
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Transparency indicators */}
      {profile.transparency_indicators.length > 0 && (
        <section className="mb-6 bg-surface-card rounded-lg border border-border-default p-5" aria-labelledby="indicators-heading">
          <h2 id="indicators-heading" className="text-h3 font-semibold text-text-primary mb-3">Transparency Indicators</h2>
          <dl className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            {profile.transparency_indicators.map((item, i) => (
              <div key={i} className="bg-surface-subtle rounded p-3">
                <dt className="text-xs text-text-muted">{item.label}</dt>
                <dd className="mt-0.5 text-sm font-medium text-text-primary">{item.text_value ?? "Not available"}</dd>
              </div>
            ))}
          </dl>
        </section>
      )}
    </div>
  )
}
