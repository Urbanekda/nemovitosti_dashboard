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
