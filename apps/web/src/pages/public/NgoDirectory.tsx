import { useState } from "react"
import { Link } from "react-router-dom"
import { useQuery } from "@tanstack/react-query"
import { publicApi, type PublicNgoSummary } from "@/lib/api"
import { LoadingSkeleton } from "@/components/LoadingSkeleton"
import { EmptyState } from "@/components/EmptyState"
import { ErrorPanel } from "@/components/ErrorPanel"

export function NgoDirectory() {
  const [search, setSearch] = useState("")
  const [state, setState] = useState("")
  const [sector, setSector] = useState("")
  const [page, setPage] = useState(1)

  const { data, isLoading, error } = useQuery({
    queryKey: ["public-ngos", search, state, sector, page],
    queryFn: () => publicApi.searchNgos({ search, state, sector, page, page_size: 20 }),
  })

  return (
    <div className="max-w-content mx-auto px-4 py-8">
      <div className="mb-6">
        <h1 className="text-h1 font-semibold text-text-primary">Explore NGOs</h1>
        <p className="mt-1 text-sm text-text-secondary">
          Browse published NGO transparency profiles. All information is sourced from approved disclosures.
        </p>
      </div>

      {/* Search and filters */}
      <div className="bg-surface-card rounded-lg border border-border-default p-4 mb-6">
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
          <div>
            <label htmlFor="search" className="block text-xs font-medium text-text-secondary mb-1">Search by name</label>
            <input
              id="search"
              type="search"
              placeholder="NGO name…"
              value={search}
              onChange={(e) => { setSearch(e.target.value); setPage(1) }}
              className="block w-full rounded border border-border-default px-3 py-2 text-sm focus:border-brand-primary focus:outline-none focus:ring-1 focus:ring-brand-primary"
            />
          </div>
          <div>
            <label htmlFor="state-filter" className="block text-xs font-medium text-text-secondary mb-1">State</label>
            <input
              id="state-filter"
              type="text"
              placeholder="e.g. Maharashtra"
              value={state}
              onChange={(e) => { setState(e.target.value); setPage(1) }}
              className="block w-full rounded border border-border-default px-3 py-2 text-sm focus:border-brand-primary focus:outline-none focus:ring-1 focus:ring-brand-primary"
            />
          </div>
          <div>
            <label htmlFor="sector-filter" className="block text-xs font-medium text-text-secondary mb-1">Sector</label>
            <input
              id="sector-filter"
              type="text"
              placeholder="e.g. Education"
              value={sector}
              onChange={(e) => { setSector(e.target.value); setPage(1) }}
              className="block w-full rounded border border-border-default px-3 py-2 text-sm focus:border-brand-primary focus:outline-none focus:ring-1 focus:ring-brand-primary"
            />
          </div>
        </div>
      </div>

      {/* Results */}
      {isLoading && (
        <div className="space-y-3">
          {[1,2,3].map(i => <LoadingSkeleton key={i} className="h-24" />)}
        </div>
      )}
      {error && <ErrorPanel message="Could not load NGO results. Please try again." />}
      {data?.data && data.data.length === 0 && (
        <EmptyState
          title="No NGOs found"
          description="Try adjusting your search terms or filters."
        />
      )}
      {data?.data && data.data.length > 0 && (
        <div className="space-y-3">
          {data.data.map((ngo: PublicNgoSummary) => (
            <Link
              key={ngo.organization_id}
              to={`/ngos/${ngo.organization_id}`}
              className="block bg-surface-card rounded-lg border border-border-default p-4 hover:border-brand-primary/40 transition-colors"
            >
              <h2 className="text-h4 font-medium text-text-primary">{ngo.public_name}</h2>
              <p className="text-sm text-text-secondary mt-0.5">
                {ngo.public_state} · {ngo.public_district} · {ngo.public_sector}
              </p>
              {ngo.public_description && (
                <p className="text-sm text-text-muted mt-1 line-clamp-2">{ngo.public_description}</p>
              )}
              <p className="text-xs text-text-muted mt-2">
                Published: {new Date(ngo.published_at).toLocaleDateString('en-IN', { day: 'numeric', month: 'short', year: 'numeric' })}
              </p>
            </Link>
          ))}
        </div>
      )}

      {/* Pagination */}
      {data?.meta && data.meta.total_pages > 1 && (
        <div className="mt-6 flex items-center justify-between text-sm text-text-secondary">
          <p>Showing page {data.meta.page} of {data.meta.total_pages} ({data.meta.total} results)</p>
          <div className="flex gap-2">
            <button
              onClick={() => setPage(p => Math.max(1, p - 1))}
              disabled={page === 1}
              className="px-3 py-1 rounded border border-border-default disabled:opacity-40 hover:bg-surface-subtle"
            >
              Previous
            </button>
            <button
              onClick={() => setPage(p => p + 1)}
              disabled={page >= data.meta.total_pages}
              className="px-3 py-1 rounded border border-border-default disabled:opacity-40 hover:bg-surface-subtle"
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  )
}
