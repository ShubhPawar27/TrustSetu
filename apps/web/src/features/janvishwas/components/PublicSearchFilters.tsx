import type { PublicFacetsData } from '@/features/janvishwas/types'

interface PublicSearchFiltersProps {
  search: string
  state: string
  district: string
  sector: string
  financialYear?: string
  fundingType?: string
  sort: 'recent' | 'name_asc'
  facets?: PublicFacetsData
  onSearchChange: (val: string) => void
  onStateChange: (val: string) => void
  onDistrictChange: (val: string) => void
  onSectorChange: (val: string) => void
  onFinancialYearChange?: (val: string) => void
  onFundingTypeChange?: (val: string) => void
  onSortChange: (val: 'recent' | 'name_asc') => void
  onClearAll: () => void
}

export function PublicSearchFilters({
  search,
  state,
  district,
  sector,
  financialYear = '',
  fundingType = '',
  sort,
  facets,
  onSearchChange,
  onStateChange,
  onDistrictChange,
  onSectorChange,
  onFinancialYearChange,
  onFundingTypeChange,
  onSortChange,
  onClearAll,
}: PublicSearchFiltersProps) {
  const hasFilters = Boolean(
    search.trim() ||
      state.trim() ||
      district.trim() ||
      sector.trim() ||
      financialYear.trim() ||
      fundingType.trim()
  )
  const districtOptions = state.trim()
    ? (facets?.districts_by_state?.[state.trim()] ?? [])
    : Array.from(new Set(Object.values(facets?.districts_by_state ?? {}).flat())).sort()

  return (
    <section
      aria-label="NGO discovery filters"
      className="bg-surface-card rounded-lg border border-border-default p-4 space-y-3"
    >
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-5 gap-3">
        <div>
          <label htmlFor="pub-search-name" className="block text-xs font-medium text-text-secondary mb-1">
            NGO Name
          </label>
          <input
            id="pub-search-name"
            type="search"
            maxLength={120}
            placeholder="Search approved NGO name…"
            value={search}
            onChange={(e) => onSearchChange(e.target.value)}
            className="block w-full rounded border border-border-default px-3 py-2 text-sm text-text-primary focus:border-brand-primary focus:outline-none focus:ring-1 focus:ring-brand-primary"
          />
        </div>

        <div>
          <label htmlFor="pub-filter-state" className="block text-xs font-medium text-text-secondary mb-1">
            State
          </label>
          <input
            id="pub-filter-state"
            type="text"
            list="pub-states-datalist"
            maxLength={100}
            placeholder="e.g. Maharashtra"
            value={state}
            onChange={(e) => onStateChange(e.target.value)}
            className="block w-full rounded border border-border-default px-3 py-2 text-sm text-text-primary focus:border-brand-primary focus:outline-none focus:ring-1 focus:ring-brand-primary"
          />
          <datalist id="pub-states-datalist">
            {(facets?.states ?? []).map((st) => (
              <option key={st} value={st} />
            ))}
          </datalist>
        </div>

        <div>
          <label htmlFor="pub-filter-district" className="block text-xs font-medium text-text-secondary mb-1">
            District
          </label>
          <input
            id="pub-filter-district"
            type="text"
            list="pub-districts-datalist"
            maxLength={100}
            placeholder="e.g. Amravati"
            value={district}
            onChange={(e) => onDistrictChange(e.target.value)}
            className="block w-full rounded border border-border-default px-3 py-2 text-sm text-text-primary focus:border-brand-primary focus:outline-none focus:ring-1 focus:ring-brand-primary"
          />
          <datalist id="pub-districts-datalist">
            {districtOptions.map((d) => (
              <option key={d} value={d} />
            ))}
          </datalist>
        </div>

        <div>
          <label htmlFor="pub-filter-sector" className="block text-xs font-medium text-text-secondary mb-1">
            Sector
          </label>
          <input
            id="pub-filter-sector"
            type="text"
            list="pub-sectors-datalist"
            maxLength={100}
            placeholder="e.g. Rural Water & Sanitation"
            value={sector}
            onChange={(e) => onSectorChange(e.target.value)}
            className="block w-full rounded border border-border-default px-3 py-2 text-sm text-text-primary focus:border-brand-primary focus:outline-none focus:ring-1 focus:ring-brand-primary"
          />
          <datalist id="pub-sectors-datalist">
            {(facets?.sectors ?? []).map((sec) => (
              <option key={sec} value={sec} />
            ))}
          </datalist>
        </div>

        <div>
          <label htmlFor="pub-sort-select" className="block text-xs font-medium text-text-secondary mb-1">
            Sort Order
          </label>
          <select
            id="pub-sort-select"
            value={sort}
            onChange={(e) => onSortChange(e.target.value as 'recent' | 'name_asc')}
            className="block w-full rounded border border-border-default bg-surface-card px-3 py-2 text-sm text-text-primary focus:border-brand-primary focus:outline-none focus:ring-1 focus:ring-brand-primary"
          >
            <option value="recent">Recently Published</option>
            <option value="name_asc">Name (A–Z)</option>
          </select>
        </div>
      </div>

      {(onFinancialYearChange || onFundingTypeChange) && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3 pt-1">
          {onFinancialYearChange && (
            <div>
              <label htmlFor="pub-filter-fy" className="block text-xs font-medium text-text-secondary mb-1">
                Financial Year
              </label>
              <select
                id="pub-filter-fy"
                value={financialYear}
                onChange={(e) => onFinancialYearChange(e.target.value)}
                className="block w-full rounded border border-border-default bg-surface-card px-3 py-2 text-sm text-text-primary focus:border-brand-primary focus:outline-none focus:ring-1 focus:ring-brand-primary"
              >
                <option value="">All Financial Years</option>
                {(facets?.financial_years ?? []).map((fy) => (
                  <option key={fy} value={fy}>
                    {fy}
                  </option>
                ))}
              </select>
            </div>
          )}
          {onFundingTypeChange && (
            <div>
              <label htmlFor="pub-filter-funding" className="block text-xs font-medium text-text-secondary mb-1">
                Funding Type
              </label>
              <select
                id="pub-filter-funding"
                value={fundingType}
                onChange={(e) => onFundingTypeChange(e.target.value)}
                className="block w-full rounded border border-border-default bg-surface-card px-3 py-2 text-sm text-text-primary focus:border-brand-primary focus:outline-none focus:ring-1 focus:ring-brand-primary"
              >
                <option value="">All Funding Categories</option>
                {(facets?.funding_types ?? ['indian_gov_grant', 'csr', 'domestic_philanthropy', 'international_development']).map((ft) => (
                  <option key={ft} value={ft}>
                    {ft.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())}
                  </option>
                ))}
              </select>
            </div>
          )}
        </div>
      )}

      {hasFilters && (
        <div className="flex justify-end">
          <button
            type="button"
            onClick={onClearAll}
            className="px-3 py-1 rounded border border-border-default text-xs font-medium text-text-secondary hover:bg-surface-subtle hover:text-text-primary transition-colors"
          >
            Clear Filters
          </button>
        </div>
      )}
    </section>
  )
}
