import { PageHeader } from '@/components/PageHeader'
import { useEffect, useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
  useDebouncedValue,
  usePublicNgoFacets,
  usePublicNgoSearch,
} from '@/features/janvishwas/hooks/useJanvishwas'
import { PublicSearchFilters } from '@/features/janvishwas/components/PublicSearchFilters'
import { PublicNgoCard } from '@/features/janvishwas/components/PublicNgoCard'
import { PublicEmptyState } from '@/features/janvishwas/components/PublicEmptyState'
import { PublicErrorState } from '@/features/janvishwas/components/PublicErrorState'
import { LoadingSkeleton } from '@/components/LoadingSkeleton'

export function NgoDirectoryPage() {
  const [searchParams, setSearchParams] = useSearchParams()

  const urlSearch = searchParams.get('search') ?? ''
  const urlState = searchParams.get('state') ?? ''
  const urlDistrict = searchParams.get('district') ?? ''
  const urlSector = searchParams.get('sector') ?? ''
  const urlFinancialYear = searchParams.get('financial_year') ?? ''
  const urlFundingType = searchParams.get('funding_type') ?? ''
  const urlSort = (searchParams.get('sort') === 'name_asc' ? 'name_asc' : 'recent') as
    | 'recent'
    | 'name_asc'
  const urlPage = Math.max(1, Number(searchParams.get('page') ?? '1') || 1)

  const [searchInput, setSearchInput] = useState(urlSearch)
  const [stateInput, setStateInput] = useState(urlState)
  const [districtInput, setDistrictInput] = useState(urlDistrict)
  const [sectorInput, setSectorInput] = useState(urlSector)
  const [fyInput, setFyInput] = useState(urlFinancialYear)
  const [fundingTypeInput, setFundingTypeInput] = useState(urlFundingType)

  // Keep inputs synchronized with browser Back/Forward navigation
  useEffect(() => {
    setSearchInput(urlSearch)
    setStateInput(urlState)
    setDistrictInput(urlDistrict)
    setSectorInput(urlSector)
    setFyInput(urlFinancialYear)
    setFundingTypeInput(urlFundingType)
  }, [urlSearch, urlState, urlDistrict, urlSector, urlFinancialYear, urlFundingType])

  const debouncedSearch = useDebouncedValue(searchInput, 250)
  const debouncedState = useDebouncedValue(stateInput, 250)
  const debouncedDistrict = useDebouncedValue(districtInput, 250)
  const debouncedSector = useDebouncedValue(sectorInput, 250)

  // Sync debounced filters to URL query string cleanly
  useEffect(() => {
    const next = new URLSearchParams()
    if (debouncedSearch.trim()) next.set('search', debouncedSearch.trim())
    if (debouncedState.trim()) next.set('state', debouncedState.trim())
    if (debouncedDistrict.trim()) next.set('district', debouncedDistrict.trim())
    if (debouncedSector.trim()) next.set('sector', debouncedSector.trim())
    if (fyInput.trim()) next.set('financial_year', fyInput.trim())
    if (fundingTypeInput.trim()) next.set('funding_type', fundingTypeInput.trim())
    if (urlSort !== 'recent') next.set('sort', urlSort)

    const filterChanged =
      debouncedSearch.trim() !== urlSearch ||
      debouncedState.trim() !== urlState ||
      debouncedDistrict.trim() !== urlDistrict ||
      debouncedSector.trim() !== urlSector ||
      fyInput.trim() !== urlFinancialYear ||
      fundingTypeInput.trim() !== urlFundingType
    const targetPage = filterChanged ? 1 : urlPage
    if (targetPage > 1) next.set('page', String(targetPage))

    if (next.toString() !== searchParams.toString()) {
      setSearchParams(next, { replace: true })
    }
  }, [debouncedSearch, debouncedState, debouncedDistrict, debouncedSector, fyInput, fundingTypeInput])

  useEffect(() => {
    document.title = 'Explore Approved NGOs — TrustSetu'
  }, [])

  const facetsQuery = usePublicNgoFacets()
  const searchQuery = usePublicNgoSearch({
    search: debouncedSearch.trim() || undefined,
    state: debouncedState.trim() || undefined,
    district: debouncedDistrict.trim() || undefined,
    sector: debouncedSector.trim() || undefined,
    financial_year: fyInput.trim() || undefined,
    funding_type: fundingTypeInput.trim() || undefined,
    sort: urlSort,
    page: urlPage,
    page_size: 20,
  })

  function handleSortChange(nextSort: 'recent' | 'name_asc') {
    const next = new URLSearchParams(searchParams)
    if (nextSort === 'recent') next.delete('sort')
    else next.set('sort', nextSort)
    next.delete('page')
    setSearchParams(next)
  }

  function handlePageChange(nextPage: number) {
    const next = new URLSearchParams(searchParams)
    if (nextPage <= 1) next.delete('page')
    else next.set('page', String(nextPage))
    setSearchParams(next)
  }

  function handleClearAll() {
    setSearchInput('')
    setStateInput('')
    setDistrictInput('')
    setSectorInput('')
    setFyInput('')
    setFundingTypeInput('')
    setSearchParams(new URLSearchParams())
  }

  const results = searchQuery.data?.data ?? []
  const meta = searchQuery.data?.meta
  const hasFilters = Boolean(
    debouncedSearch.trim() ||
      debouncedState.trim() ||
      debouncedDistrict.trim() ||
      debouncedSector.trim() ||
      fyInput.trim() ||
      fundingTypeInput.trim()
  )

  return (
    <div className="max-w-content mx-auto px-4 py-8 space-y-6">
      <PageHeader>
        <h1 className="text-h1 font-semibold text-text-primary">Explore Approved NGOs</h1>
        <p className="mt-1 text-sm text-text-secondary">
          Search and filter currently published JANVISHWAS transparency profiles. Drafts,
          unsubmitted records, and retracted snapshots are excluded.
        </p>
      </PageHeader>

      <PublicSearchFilters
        search={searchInput}
        state={stateInput}
        district={districtInput}
        sector={sectorInput}
        financialYear={fyInput}
        fundingType={fundingTypeInput}
        sort={urlSort}
        facets={facetsQuery.data?.data}
        onSearchChange={setSearchInput}
        onStateChange={setStateInput}
        onDistrictChange={setDistrictInput}
        onSectorChange={setSectorInput}
        onFinancialYearChange={setFyInput}
        onFundingTypeChange={setFundingTypeInput}
        onSortChange={handleSortChange}
        onClearAll={handleClearAll}
      />

      {/* Live status & count bar */}
      <div
        className="flex flex-wrap items-center justify-between gap-2 text-xs text-text-secondary"
        role="status"
        aria-live="polite"
      >
        <span>
          {searchQuery.isLoading
            ? 'Searching published snapshots…'
            : searchQuery.isFetching
              ? 'Updating search results…'
              : meta
                ? `${meta.total} published NGO${meta.total === 1 ? '' : 's'} found`
                : 'Published NGO directory'}
        </span>
        {meta && meta.total > 0 && (
          <span>
            Page {meta.page} of {meta.total_pages}
          </span>
        )}
      </div>

      {searchQuery.isLoading ? (
        <div className="space-y-3" aria-label="Loading published NGO profiles">
          {[1, 2, 3].map((i) => (
            <LoadingSkeleton key={i} className="h-28" />
          ))}
        </div>
      ) : searchQuery.isError ? (
        <PublicErrorState
          error={searchQuery.error}
          fallbackMessage="Could not load published NGO results. Please try again."
          onRetry={() => searchQuery.refetch()}
        />
      ) : results.length === 0 ? (
        <PublicEmptyState
          title={hasFilters ? 'No matching published NGOs found' : 'No published NGOs available yet'}
          description={
            hasFilters
              ? 'No active published disclosure snapshot matches the selected name, state, district, or sector filters.'
              : 'No organizations currently have an active published disclosure snapshot.'
          }
          action={
            hasFilters ? (
              <button
                type="button"
                onClick={handleClearAll}
                className="px-4 py-2 rounded-md border border-border-default bg-surface-card text-xs font-medium text-text-primary hover:bg-surface-subtle"
              >
                Clear All Filters
              </button>
            ) : undefined
          }
        />
      ) : (
        <div className="space-y-3">
          {results.map((ngo) => (
            <PublicNgoCard key={ngo.organization_id} ngo={ngo} />
          ))}
        </div>
      )}

      {meta && meta.total_pages > 1 && (
        <nav
          aria-label="NGO search pagination"
          className="pt-2 flex flex-wrap items-center justify-between gap-3 text-sm text-text-secondary"
        >
          <p>
            Showing page {meta.page} of {meta.total_pages} ({meta.total} total)
          </p>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => handlePageChange(Math.max(1, meta.page - 1))}
              disabled={meta.page <= 1}
              className="px-3.5 py-1.5 rounded border border-border-default bg-surface-card text-xs font-medium disabled:opacity-40 hover:bg-surface-subtle"
            >
              Previous
            </button>
            <button
              type="button"
              onClick={() => handlePageChange(meta.page + 1)}
              disabled={meta.page >= meta.total_pages}
              className="px-3.5 py-1.5 rounded border border-border-default bg-surface-card text-xs font-medium disabled:opacity-40 hover:bg-surface-subtle"
            >
              Next
            </button>
          </div>
        </nav>
      )}
    </div>
  )
}
