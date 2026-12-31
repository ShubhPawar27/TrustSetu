import { BrandMark, TRUSTSETU_TAGLINE } from '@/components/BrandMark'
import { PageHeader } from '@/components/PageHeader'
import { useEffect, useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { usePublicNgoFacets, usePublicNgoSearch } from '@/features/janvishwas/hooks/useJanvishwas'
import { publicApi, type PublicAnalyticsData } from '@/lib/api'
import { PublicNgoCard } from '@/features/janvishwas/components/PublicNgoCard'
import { PublicErrorState } from '@/features/janvishwas/components/PublicErrorState'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'

export function JanvishwasHomePage() {
  const navigate = useNavigate()
  const [searchInput, setSearchInput] = useState('')
  const [selectedState, setSelectedState] = useState('')
  const [selectedSector, setSelectedSector] = useState('')
  const [analytics, setAnalytics] = useState<PublicAnalyticsData | null>(null)

  const facetsQuery = usePublicNgoFacets()
  const recentQuery = usePublicNgoSearch({ page: 1, page_size: 3, sort: 'recent' })

  useEffect(() => {
    void publicApi.getAnalytics().then((r) => setAnalytics(r.data)).catch(() => setAnalytics(null))
  }, [])

  const facets = facetsQuery.data?.data
  const recentNgos = recentQuery.data?.data ?? []

  function handleSearchSubmit(e: FormEvent) {
    e.preventDefault()
    const params = new URLSearchParams()
    if (searchInput.trim()) params.set('search', searchInput.trim())
    if (selectedState.trim()) params.set('state', selectedState.trim())
    if (selectedSector.trim()) params.set('sector', selectedSector.trim())
    const qs = params.toString()
    navigate(qs ? `/ngos?${qs}` : '/ngos')
  }

  return (
    <div className="portal-container portal-home">
      <section className="portal-hero">
        <PageHeader className="hero-copy">
          <div className="mb-4">
            <BrandMark size="lg" />
          </div>
          <p className="section-label">{TRUSTSETU_TAGLINE}</p>
          <h1>Public records.<br /><em>Clearer insight.</em></h1>
          <p>Explore NGO funding, spending and projects across India. Follow each published disclosure back to its source.</p>
          <div className="hero-actions">
            <Link className="portal-action" to="/ngos">Explore NGOs</Link>
            <Link className="text-action" to="/guide">How it works</Link>
          </div>
        </PageHeader>
        <img
          className="hero-art"
          src="/trustsetu-hero.png"
          alt="A connected map of India beside a verification shield, financial records and a magnifying glass"
          width={1448}
          height={1086}
        />
      </section>
      <section className="directory-search">
        <p className="section-label">Public directory</p>
        <h2>Discover Approved NGO Transparency Disclosures</h2>
        <form
          onSubmit={handleSearchSubmit}
          aria-label="Search published NGO disclosures"
          className="grid grid-cols-1 md:grid-cols-12 gap-3 pt-2"
        >
          <div className="md:col-span-5">
            <label htmlFor="home-search-input" className="block text-xs font-medium text-text-secondary mb-1">
              NGO Name
            </label>
            <input
              id="home-search-input"
              type="search"
              maxLength={120}
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Search published NGO name…"
              className="block w-full rounded-md border border-border-default px-3.5 py-2.5 text-sm text-text-primary focus:border-brand-primary focus:outline-none focus:ring-1 focus:ring-brand-primary"
            />
          </div>

          <div className="md:col-span-3">
            <label htmlFor="home-state-select" className="block text-xs font-medium text-text-secondary mb-1">
              State
            </label>
            <select
              id="home-state-select"
              value={selectedState}
              onChange={(e) => setSelectedState(e.target.value)}
              className="block w-full rounded-md border border-border-default bg-surface-card px-3 py-2.5 text-sm text-text-primary focus:border-brand-primary focus:outline-none focus:ring-1 focus:ring-brand-primary"
            >
              <option value="">All states</option>
              {(facets?.states ?? []).map((st) => (
                <option key={st} value={st}>
                  {st}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-2">
            <label htmlFor="home-sector-select" className="block text-xs font-medium text-text-secondary mb-1">
              Sector
            </label>
            <select
              id="home-sector-select"
              value={selectedSector}
              onChange={(e) => setSelectedSector(e.target.value)}
              className="block w-full rounded-md border border-border-default bg-surface-card px-3 py-2.5 text-sm text-text-primary focus:border-brand-primary focus:outline-none focus:ring-1 focus:ring-brand-primary"
            >
              <option value="">All sectors</option>
              {(facets?.sectors ?? []).map((sec) => (
                <option key={sec} value={sec}>
                  {sec}
                </option>
              ))}
            </select>
          </div>

          <div className="md:col-span-2 flex items-end">
            <button
              type="submit"
              className="w-full rounded-md bg-brand-primary px-4 py-2.5 text-sm font-medium text-white hover:bg-brand-hover transition-colors"
            >
              Search NGOs
            </button>
          </div>
        </form>

        {facetsQuery.isError ? (
          <p role="status" className="directory-meta">Location and sector filters are unavailable. You can still search by name. <button onClick={() => facetsQuery.refetch()} className="text-action">Retry filters</button></p>
        ) : facets && (
          <p className="directory-meta">{facets.published_ngos_count} published NGOs · {facets.states.length} states · {facets.sectors.length} sectors</p>
        )}
      </section>

      {/* Recently Published Snapshots */}
      <section aria-labelledby="recent-published-heading" className="space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 id="recent-published-heading" className="text-h2 font-semibold text-text-primary">
            Recently published profiles
          </h2>
          <Link to="/ngos" className="text-sm font-medium text-link hover:underline">
            Browse directory
          </Link>
        </div>

        {recentQuery.isLoading ? (
          <div className="space-y-3">
            <LoadingSkeleton className="h-28" />
            <LoadingSkeleton className="h-28" />
          </div>
        ) : recentQuery.isError ? (
          <PublicErrorState error={recentQuery.error} onRetry={() => recentQuery.refetch()} />
        ) : recentNgos.length === 0 ? (
          <div className="rounded-lg border border-border-default bg-surface-card p-6 text-sm text-text-secondary">
            No approved NGO disclosures are currently published.
          </div>
        ) : (
          <div className="space-y-3">
            {recentNgos.map((ngo) => (
              <PublicNgoCard key={ngo.organization_id} ngo={ngo} />
            ))}
          </div>
        )}
      </section>

      <section className="guide-promo">
        <div><p className="section-label">Reader’s guide</p><h2>What does a disclosure tell you?</h2>
        <p>Understand source labels, reporting periods and the limits of a public profile.</p></div>
        <Link className="portal-action" to="/guide">Read the guide</Link>
      </section>

      {analytics && analytics.published_ngos > 0 && (
        <section aria-labelledby="public-analytics-heading" className="rounded-lg border border-border-default bg-surface-card p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="section-label">Transparency analytics</p>
              <h2 id="public-analytics-heading" className="text-h2 font-semibold text-text-primary">
                Published Disclosures by Sector &amp; Geography
              </h2>
            </div>
            <span className="text-xs text-text-muted">
              Derived strictly from {analytics.published_ngos} approved real-world snapshot(s)
            </span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-6 text-sm">
            <div>
              <h3 className="text-xs font-semibold uppercase text-text-secondary mb-2">By Sector</h3>
              <ul className="space-y-1.5" aria-label="Published disclosures by sector">
                {analytics.by_sector.slice(0, 6).map((row) => (
                  <li key={row.sector} className="flex items-center justify-between border-b border-border-default pb-1">
                    <span className="text-text-primary">{row.sector}</span>
                    <span className="font-mono text-xs text-text-secondary">{row.count}</span>
                  </li>
                ))}
              </ul>
            </div>
            <div>
              <h3 className="text-xs font-semibold uppercase text-text-secondary mb-2">By State</h3>
              <ul className="space-y-1.5" aria-label="Published disclosures by state">
                {analytics.by_state.slice(0, 6).map((row) => (
                  <li key={row.state} className="flex items-center justify-between border-b border-border-default pb-1">
                    <span className="text-text-primary">{row.state}</span>
                    <span className="font-mono text-xs text-text-secondary">{row.count}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </section>
      )}
    </div>
  )
}
