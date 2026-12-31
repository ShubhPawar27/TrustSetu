import { PageHeader } from '@/components/PageHeader'
import { useEffect } from 'react'
import { Link, useParams } from 'react-router-dom'
import { usePublicNgoProfile } from '@/features/janvishwas/hooks/useJanvishwas'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'
import { PublicErrorState } from '@/features/janvishwas/components/PublicErrorState'
import { ReportingPeriodLabel } from '@/features/janvishwas/components/ReportingPeriodLabel'
import { PublicationTimestamp } from '@/features/janvishwas/components/PublicationTimestamp'
import { PublicFinancialSummary } from '@/features/janvishwas/components/PublicFinancialSummary'
import { PublicFundingChart } from '@/features/janvishwas/components/PublicFundingChart'
import { PublicExpenditureChart } from '@/features/janvishwas/components/PublicExpenditureChart'
import { PublishedProjectCard } from '@/features/janvishwas/components/PublishedProjectCard'
import { DisclosureAvailabilityIndicator } from '@/features/janvishwas/components/DisclosureAvailabilityIndicator'
import { AskAssistantPanel } from '@/features/askjanvishwas/components/AskAssistantPanel'
import { SourceReferencePanel } from '@/features/janvishwas/components/SourceReferencePanel'
import { SourceStatusLabel } from '@/features/janvishwas/components/SourceStatusLabel'

export function NgoTransparencyProfilePage() {
  const { organizationId } = useParams<{ organizationId: string }>()
  const profileQuery = usePublicNgoProfile(organizationId)
  const profile = profileQuery.data?.data

  useEffect(() => {
    if (profile?.organization.public_name) {
      document.title = `${profile.organization.public_name} — TrustSetu`
    } else {
      document.title = 'NGO Transparency Profile — TrustSetu'
    }
  }, [profile?.organization.public_name])

  if (profileQuery.isLoading) {
    return (
      <div className="max-w-content mx-auto px-4 py-8 space-y-4">
        <LoadingSkeleton className="h-8 w-72" />
        <LoadingSkeleton className="h-36" />
        <LoadingSkeleton className="h-64" />
      </div>
    )
  }

  if (profileQuery.isError || !profile) {
    return (
      <div className="max-w-content mx-auto px-4 py-8 space-y-4">
        <nav aria-label="Breadcrumb" className="text-xs text-text-secondary">
          <Link to="/" className="text-link hover:underline">
            Home
          </Link>
          <span aria-hidden="true"> / </span>
          <Link to="/ngos" className="text-link hover:underline">
            Explore NGOs
          </Link>
        </nav>
        <PublicErrorState
          error={profileQuery.error}
          fallbackMessage="This NGO profile could not be loaded or is not publicly available."
          onRetry={() => profileQuery.refetch()}
        />
      </div>
    )
  }

  const periodLabel =
    profile.reporting_period?.label ??
    (profile.publication.reporting_period_start && profile.publication.reporting_period_end
      ? `${profile.publication.reporting_period_start} to ${profile.publication.reporting_period_end}`
      : 'Reporting period not specified')

  const geography = `${profile.organization.public_state}, ${profile.organization.public_district}`
  const registrations = profile.registrations ?? []
  const sources = profile.sources ?? []

  return (
    <div className="max-w-content mx-auto px-4 py-8 space-y-8">
      {/* Accessible Breadcrumbs */}
      <nav aria-label="Breadcrumb" className="flex flex-wrap items-center gap-1.5 text-xs text-text-secondary">
        <Link to="/" className="text-link hover:underline">
          JANVISHWAS Home
        </Link>
        <span aria-hidden="true">/</span>
        <Link to="/ngos" className="text-link hover:underline">
          Explore NGOs
        </Link>
        <span aria-hidden="true">/</span>
        <span aria-current="page" className="font-medium text-text-primary">
          {profile.organization.public_name}
        </span>
      </nav>

      {/* Organization Overview Header */}
      <PageHeader className="rounded-lg border border-border-default bg-surface-card p-6 space-y-4">
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="text-h1 font-semibold text-text-primary">
              {profile.organization.public_name}
            </h1>
            <p className="mt-1 text-sm text-text-secondary">
              {profile.organization.public_state} · {profile.organization.public_district} ·{' '}
              {profile.organization.public_sector}
            </p>
          </div>
          <PublicationTimestamp
            publishedAt={profile.publication.published_at}
            versionNumber={profile.publication.version_number}
          />
        </div>

        {profile.organization.public_description && (
          <p className="text-body text-text-primary whitespace-pre-line">
            {profile.organization.public_description}
          </p>
        )}

        <div className="flex flex-wrap items-center gap-4 text-xs text-text-secondary">
          <ReportingPeriodLabel
            startDate={profile.publication.reporting_period_start}
            endDate={profile.publication.reporting_period_end}
            label={periodLabel}
          />
        </div>

        <div className="rounded-md border border-border-default bg-surface-subtle p-3.5 text-xs text-text-secondary">
          <strong>Disclosure Notice:</strong> Figures below come exclusively from approved public
          snapshot v{profile.publication.version_number}. Missing fields are shown as{' '}
          <strong>Not available</strong> rather than zero. This profile is not an official
          government certification or NGO trustworthiness score.
        </div>

        {/* Accessible In-Page Section Links */}
        <nav
          aria-label="Profile sections"
          className="pt-2 border-t border-border-default flex flex-wrap gap-3 text-xs font-medium"
        >
          <a href="#section-funding" className="text-link hover:underline">
            Funding Summary
          </a>
          <a href="#section-expenditure" className="text-link hover:underline">
            Expenditure Breakdown
          </a>
          <a href="#section-projects" className="text-link hover:underline">
            Published Projects
          </a>
          <a href="#section-registrations" className="text-link hover:underline">
            Registrations &amp; FCRA
          </a>
          <a href="#section-indicators" className="text-link hover:underline">
            Transparency Indicators
          </a>
          <a href="#section-sources" className="text-link hover:underline">
            Source References
          </a>
          <a href="#section-ask" className="text-brand-primary font-semibold hover:underline">
            Ask about this NGO
          </a>
        </nav>
      </PageHeader>

      {/* Funding Summary + Visualization (PUB-04) */}
      <section
        id="section-funding"
        aria-labelledby="funding-heading"
        className="rounded-lg border border-border-default bg-surface-card p-6 space-y-5"
      >
        <div>
          <h2 id="funding-heading" className="text-h2 font-semibold text-text-primary">
            Reported Funding
          </h2>
          <p className="mt-1 text-xs text-text-secondary">
            Approved grant awards are displayed separately from actual funding received.
          </p>
        </div>

        <PublicFinancialSummary
          funding={profile.funding}
          expenditure={profile.expenditure}
          periodLabel={periodLabel}
        />

        <PublicFundingChart
          funding={profile.funding}
          expenditure={profile.expenditure}
          periodLabel={periodLabel}
        />
      </section>

      {/* Expenditure Visualization (PUB-05) */}
      <section
        id="section-expenditure"
        aria-labelledby="expenditure-heading"
        className="rounded-lg border border-border-default bg-surface-card p-6 space-y-4"
      >
        <h2 id="expenditure-heading" className="text-h2 font-semibold text-text-primary">
          Reported Expenditure
        </h2>
        <PublicExpenditureChart expenditure={profile.expenditure} periodLabel={periodLabel} />
      </section>

      {/* Published Projects (PUB-06) */}
      <section
        id="section-projects"
        aria-labelledby="projects-heading"
        className="rounded-lg border border-border-default bg-surface-card p-6 space-y-4"
      >
        <h2 id="projects-heading" className="text-h2 font-semibold text-text-primary">
          Published Projects
        </h2>
        {profile.projects.length === 0 ? (
          <p className="text-sm text-text-secondary">
            No project summaries are included in the current published snapshot.
          </p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {profile.projects.map((proj, idx) => (
              <PublishedProjectCard
                key={idx}
                project={proj}
                sector={profile.organization.public_sector}
                geography={geography}
                periodLabel={periodLabel}
              />
            ))}
          </div>
        )}
      </section>

      {/* Registrations & FCRA (FR-10.5 / AT-16) */}
      <section
        id="section-registrations"
        aria-labelledby="registrations-heading"
        className="rounded-lg border border-border-default bg-surface-card p-6 space-y-4"
      >
        <div>
          <h2 id="registrations-heading" className="text-h2 font-semibold text-text-primary">
            Registrations &amp; FCRA Reference Information
          </h2>
          <p className="mt-1 text-xs text-text-secondary">
            Registration and FCRA indicators appear only when authorized and sourced. Absence of
            FCRA data does not imply non-compliance.
          </p>
        </div>
        {registrations.length === 0 ? (
          <div className="rounded border border-border-default bg-surface-subtle/40 p-4 text-sm text-text-secondary space-y-1">
            <p className="font-medium text-text-primary">
              Registration &amp; FCRA reference details: Not assessed / Not disclosed
            </p>
            <p className="text-xs text-text-muted">
              No public registration or FCRA items were included in this approved snapshot.
            </p>
          </div>
        ) : (
          <div className="space-y-3">
            {registrations.map((reg, idx) => (
              <div
                key={idx}
                className="rounded border border-border-default p-4 flex flex-wrap items-center justify-between gap-3"
              >
                <div className="space-y-1">
                  <p className="text-sm font-medium text-text-primary">{reg.label}</p>
                  <p className="text-sm text-text-secondary">{reg.text_value ?? 'Not available'}</p>
                  <div className="flex flex-wrap items-center gap-2 text-xs text-text-muted">
                    <SourceStatusLabel status={reg.source_status} />
                    <span>
                      {reg.source_name} ({reg.source_date})
                    </span>
                  </div>
                </div>
              </div>
            ))}
          </div>
        )}
      </section>

      {/* Transparency Indicators (PUB-07) */}
      <section
        id="section-indicators"
        aria-labelledby="indicators-heading"
        className="rounded-lg border border-border-default bg-surface-card p-6 space-y-4"
      >
        <div>
          <h2 id="indicators-heading" className="text-h2 font-semibold text-text-primary">
            Transparency &amp; Disclosure Availability Indicators
          </h2>
          <p className="mt-1 text-xs text-text-secondary">
            Descriptive availability and date indicators only. No composite trust or fraud ratings
            are generated.
          </p>
        </div>
        <DisclosureAvailabilityIndicator indicators={profile.transparency_indicators} />
      </section>

      {/* Sources Summary (FR-10.3) */}
      <section
        id="section-sources"
        aria-labelledby="sources-heading"
        className="rounded-lg border border-border-default bg-surface-card p-6 space-y-4"
      >
        <h2 id="sources-heading" className="text-h2 font-semibold text-text-primary">
          Attributed Source References
        </h2>
        <SourceReferencePanel
          sources={sources}
          publishedAt={profile.publication.published_at}
          periodLabel={periodLabel}
        />
      </section>

      {/* AskJANVISHWAS Citizen Q&A (Phase 15.4) */}
      <section id="section-ask" aria-label="Ask JANVISHWAS about this NGO">
        <AskAssistantPanel
          organizationId={profile.organization.id}
          organizationName={profile.organization.public_name}
        />
      </section>
    </div>
  )
}
