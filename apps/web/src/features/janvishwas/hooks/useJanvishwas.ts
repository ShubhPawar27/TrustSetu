import { useEffect, useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { janvishwasApi } from '@/features/janvishwas/api/janvishwasApi'
import type { PublicSearchParams } from '@/features/janvishwas/types'

export function useDebouncedValue<T>(value: T, delayMs: number = 250): T {
  const [debounced, setDebounced] = useState(value)

  useEffect(() => {
    const timer = window.setTimeout(() => setDebounced(value), delayMs)
    return () => window.clearTimeout(timer)
  }, [value, delayMs])

  return debounced
}

export function usePublicNgoSearch(params: PublicSearchParams) {
  return useQuery({
    queryKey: ['public-ngos', params],
    queryFn: ({ signal }) => janvishwasApi.searchNgos(params, { signal }),
    placeholderData: (previousData) => previousData,
  })
}

export function usePublicNgoFacets() {
  return useQuery({
    queryKey: ['public-ngos-facets'],
    queryFn: ({ signal }) => janvishwasApi.getFacets({ signal }),
    staleTime: 0,
  })
}

export function usePublicNgoProfile(organizationId: string | undefined) {
  return useQuery({
    queryKey: ['public-ngo', organizationId],
    queryFn: ({ signal }) => janvishwasApi.getNgoProfile(organizationId!, { signal }),
    enabled: !!organizationId,
    retry: (failureCount, err: any) => {
      const status = err?.response?.status
      if (status === 404 || status === 422 || status === 429) return false
      return failureCount < 1
    },
  })
}
