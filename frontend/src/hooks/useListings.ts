import { useQuery } from '@tanstack/react-query'
import { fetchListings, listingsQueryKey } from '../api/queries'
import type { FilterState, ListingsResponse } from '../types/listing'

export function useListings(filters: FilterState) {
  return useQuery<ListingsResponse>({
    queryKey: listingsQueryKey(filters),
    queryFn: () => fetchListings(filters),
    staleTime: 5 * 60 * 1000,
  })
}
