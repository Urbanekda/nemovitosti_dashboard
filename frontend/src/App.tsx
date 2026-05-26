import { useQuery } from '@tanstack/react-query'
import {
  citiesQueryKey,
  fetchCities,
  fetchPriceRange,
  priceRangeQueryKey,
} from './api/queries'
import { useFilterState } from './hooks/useFilterState'
import { useListings } from './hooks/useListings'
import Header from './components/layout/Header'
import FilterBar from './components/layout/FilterBar'
import SectionCard from './components/layout/SectionCard'
import ListingMap from './components/map/ListingMap'
import PriceHistogram from './components/histogram/PriceHistogram'

export default function App() {
  const { data: citiesData } = useQuery({
    queryKey: citiesQueryKey(),
    queryFn: fetchCities,
    staleTime: 5 * 60 * 1000,
  })

  const { data: priceRangeData } = useQuery({
    queryKey: priceRangeQueryKey(),
    queryFn: fetchPriceRange,
    staleTime: 5 * 60 * 1000,
  })

  const { filters, setSelectedCities, setPricePerSqmRange } = useFilterState(priceRangeData)
  const { data: listingsData, isLoading, isError } = useListings(filters)

  const listings = listingsData?.items ?? []
  const quantiles = priceRangeData?.quantiles ?? []
  const cities = citiesData?.cities ?? []

  return (
    <div className="h-screen flex flex-col bg-background text-text overflow-hidden">
      <Header
        snapshotDate={listingsData?.snapshot_date ?? null}
        listingCount={listings.length}
      />

      <FilterBar
        cities={cities}
        selectedCities={filters.selectedCities}
        onCitiesChange={setSelectedCities}
        priceRange={filters.pricePerSqmRange}
        globalMin={priceRangeData?.min_price_per_sqm ?? 0}
        globalMax={priceRangeData?.max_price_per_sqm ?? 0}
        onPriceRangeChange={setPricePerSqmRange}
      />

      {isError ? (
        <div className="flex-1 flex items-center justify-center font-mono text-xs text-muted">
          failed to load data — is the API running?
        </div>
      ) : (
        <div className="flex-1 grid grid-cols-1 lg:grid-cols-2 min-h-0" style={{ gap: '1px', background: '#1e1e1e' }}>
          <SectionCard
            title="Price Map"
            caption="Color: green = cheap · red = expensive  ·  click a point for details"
            className="min-h-0"
          >
            {isLoading ? (
              <div className="h-full bg-surface animate-pulse" />
            ) : (
              <ListingMap listings={listings} quantiles={quantiles} />
            )}
          </SectionCard>

          <SectionCard
            title="Price / m² Distribution"
            caption="Histogram of price per m² across filtered listings"
            className="min-h-0"
          >
            {isLoading ? (
              <div className="h-full bg-surface animate-pulse" />
            ) : (
              <PriceHistogram listings={listings} />
            )}
          </SectionCard>
        </div>
      )}
    </div>
  )
}
