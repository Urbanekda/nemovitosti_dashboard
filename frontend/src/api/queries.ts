import { apiFetch } from './client'
import type {
  CitiesResponse,
  DistrictsResponse,
  FilterState,
  ListingsResponse,
  OpportunitiesResponse,
  OpportunityFilters,
  PipelineStatus,
  PriceRangeResponse,
} from '../types/listing'

export const citiesQueryKey = () => ['cities'] as const

export const districtsQueryKey = (cities: string[]) => ['districts', cities] as const

export const priceRangeQueryKey = () => ['price-range'] as const

export const listingsQueryKey = (filters: FilterState) => ['listings', filters] as const

export function fetchCities(): Promise<CitiesResponse> {
  return apiFetch<CitiesResponse>('/api/cities/')
}

export function fetchDistricts(cities: string[]): Promise<DistrictsResponse> {
  return apiFetch<DistrictsResponse>('/api/districts/', {
    cities: cities.length > 0 ? cities : undefined,
  })
}

export function fetchPriceRange(): Promise<PriceRangeResponse> {
  return apiFetch<PriceRangeResponse>('/api/price-range/')
}

export function fetchListings(filters: FilterState): Promise<ListingsResponse> {
  const { selectedCities, selectedDistricts, pricePerSqmRange } = filters
  return apiFetch<ListingsResponse>('/api/listings/', {
    cities: selectedCities.length > 0 ? selectedCities : undefined,
    districts: selectedDistricts.length > 0 ? selectedDistricts : undefined,
    min_ppsqm: pricePerSqmRange[0] > 0 ? pricePerSqmRange[0] : undefined,
    max_ppsqm: pricePerSqmRange[1] < Infinity ? pricePerSqmRange[1] : undefined,
  })
}

export const opportunitiesQueryKey = (filters: OpportunityFilters) =>
  ['opportunities', filters] as const

export const pipelineStatusQueryKey = () => ['pipeline-status'] as const

export function fetchPipelineStatus(): Promise<PipelineStatus> {
  return apiFetch<PipelineStatus>('/api/pipeline/status')
}

export function triggerPipelineRun(): Promise<PipelineStatus> {
  return fetch('/api/pipeline/run', { method: 'POST' }).then((r) => {
    if (!r.ok) throw new Error(`Pipeline trigger failed: ${r.status}`)
    return r.json() as Promise<PipelineStatus>
  })
}

export function fetchOpportunities(filters: OpportunityFilters): Promise<OpportunitiesResponse> {
  const { selectedCities, selectedDistricts, minScore, selectedDispositions, maxDaysOnMarket } =
    filters
  return apiFetch<OpportunitiesResponse>('/api/opportunities/', {
    cities: selectedCities.length > 0 ? selectedCities : undefined,
    districts: selectedDistricts.length > 0 ? selectedDistricts : undefined,
    min_score: minScore > 0 ? minScore : undefined,
    dispositions: selectedDispositions.length > 0 ? selectedDispositions : undefined,
    max_days_on_market: maxDaysOnMarket ?? undefined,
  })
}
