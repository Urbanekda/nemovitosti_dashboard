import { apiFetch } from './client'
import type { CitiesResponse, FilterState, ListingsResponse, PriceRangeResponse } from '../types/listing'

export const citiesQueryKey = () => ['cities'] as const

export const priceRangeQueryKey = () => ['price-range'] as const

export const listingsQueryKey = (filters: FilterState) => ['listings', filters] as const

export function fetchCities(): Promise<CitiesResponse> {
  return apiFetch<CitiesResponse>('/api/cities/')
}

export function fetchPriceRange(): Promise<PriceRangeResponse> {
  return apiFetch<PriceRangeResponse>('/api/price-range/')
}

export function fetchListings(filters: FilterState): Promise<ListingsResponse> {
  const { selectedCities, pricePerSqmRange } = filters
  return apiFetch<ListingsResponse>('/api/listings/', {
    cities: selectedCities.length > 0 ? selectedCities : undefined,
    min_ppsqm: pricePerSqmRange[0] > 0 ? pricePerSqmRange[0] : undefined,
    max_ppsqm: pricePerSqmRange[1] < Infinity ? pricePerSqmRange[1] : undefined,
  })
}
