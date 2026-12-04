export interface ListingPoint {
  hash_id: number
  city: string | null
  district: string | null
  disposition: string | null
  size_m2: number | null
  listing_type: string | null
  price: number | null
  price_per_sqm: number | null
  gps_lat: number | null
  gps_lon: number | null
  listing_url: string | null
}

export interface ListingsResponse {
  items: ListingPoint[]
  snapshot_date: string
}

export interface CitiesResponse {
  cities: string[]
}

export interface DistrictsResponse {
  districts: string[]
}

export interface PriceRangeResponse {
  min_price_per_sqm: number
  max_price_per_sqm: number
}

export interface FilterState {
  selectedCities: string[]
  selectedDistricts: string[]
  pricePerSqmRange: [number, number]
}

export type Page = 'market' | 'opportunities'

export interface PipelineStatus {
  status: 'idle' | 'running' | 'done' | 'error'
  started_at: string | null
  finished_at: string | null
  error: string | null
}

export interface OpportunityItem {
  hash_id: number
  city: string | null
  district: string | null
  disposition: string | null
  size_m2: number | null
  price: number | null
  price_per_sqm: number | null
  listing_url: string | null
  days_on_market: number | null
  price_score: number | null
  nearby_score: number | null
  trend_score: number | null
  freshness_score: number | null
  disposition_score: number | null
  value_score: number | null
}

export interface OpportunitiesResponse {
  items: OpportunityItem[]
  snapshot_date: string
}

export interface OpportunityFilters {
  selectedCities: string[]
  selectedDistricts: string[]
  minScore: number
  selectedDispositions: string[]
  maxDaysOnMarket: number | null
}
