import { PageHeader } from '@/components/PageHeader'
import { Link, useSearchParams } from 'react-router-dom'
import { AskAssistantPanel } from '@/features/askjanvishwas/components/AskAssistantPanel'

export function AskJanvishwasPage() {
  const [searchParams] = useSearchParams()
  const preselectedOrgId = searchParams.get('org') || undefined
  const initialQuery = searchParams.get('q') || ''

  return (
    <div className="max-w-content mx-auto px-4 py-8 space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <PageHeader>
          <h1 className="text-h1 font-semibold text-text-primary">
            Ask JANVISHWAS
          </h1>
          <p className="mt-1 text-sm text-text-secondary">
            Citizen public-information assistant grounded strictly in currently published
            transparency snapshots across TrustSetu.
          </p>
        </PageHeader>
        <Link
          to="/ngos"
          className="text-sm font-medium text-brand-primary hover:underline"
        >
          Explore NGO Directory
        </Link>
      </div>

      <AskAssistantPanel
        organizationId={preselectedOrgId}
        initialQuestion={initialQuery}
      />

      <section className="rounded-lg border border-border-default bg-surface-card p-4 text-xs text-text-secondary space-y-1">
        <p className="font-medium text-text-primary">Public Scope &amp; Privacy Boundaries</p>
        <p>
          AskJANVISHWAS retrieves facts exclusively from published NGO snapshots with explicit
          reporting periods and source attribution. Private ledger transactions, underlying vendor
          invoices, beneficiary records, internal reviewer notes, and unpublished or retracted
          disclosures are never exposed.
        </p>
      </section>
    </div>
  )
}
