import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import {
  citiesQueryKey,
  districtsQueryKey,
  fetchCities,
  fetchDistricts,
  fetchPriceRange,
  priceRangeQueryKey,
} from './api/queries'
import { useFilterState } from './hooks/useFilterState'
import { useListings } from './hooks/useListings'
import type { Page } from './types/listing'
import Header from './components/layout/Header'
import FilterBar from './components/layout/FilterBar'
import SectionCard from './components/layout/SectionCard'
import ListingMap from './components/map/ListingMap'
import PriceHistogram from './components/histogram/PriceHistogram'
import OpportunitiesPage from './pages/OpportunitiesPage'

export default function App() {
  const [activePage, setActivePage] = useState<Page>('market')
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

  const {
    filters,
    pricePerSqmRangeImmediate,
    setSelectedCities,
    setSelectedDistricts,
    setPricePerSqmRange,
  } = useFilterState(priceRangeData)

  // Districts refetch automatically when city selection changes (key includes selectedCities)
  const { data: districtsData } = useQuery({
    queryKey: districtsQueryKey(filters.selectedCities),
    queryFn: () => fetchDistricts(filters.selectedCities),
    staleTime: 5 * 60 * 1000,
  })

  const { data: listingsData, isLoading, isError } = useListings(filters)

  const listings = listingsData?.items ?? []
  const cities = citiesData?.cities ?? []
  const districts = districtsData?.districts ?? []

  return (
    <div className="h-screen flex flex-col bg-background text-text overflow-hidden">
      <Header
        snapshotDate={listingsData?.snapshot_date ?? null}
        listingCount={listings.length}
        activePage={activePage}
        onPageChange={setActivePage}
      />

      {activePage === 'market' ? (
        <>
          <FilterBar
            cities={cities}
            selectedCities={filters.selectedCities}
            onCitiesChange={setSelectedCities}
            districts={districts}
            selectedDistricts={filters.selectedDistricts}
            onDistrictsChange={setSelectedDistricts}
            priceRange={pricePerSqmRangeImmediate}
            globalMin={priceRangeData?.min_price_per_sqm ?? 0}
            globalMax={priceRangeData?.max_price_per_sqm ?? 0}
            onPriceRangeChange={setPricePerSqmRange}
          />

          {isError ? (
            <div className="flex-1 flex items-center justify-center font-mono text-xs text-muted">
              failed to load data — is the API running?
            </div>
          ) : (
            <div className="flex-1 min-h-0 overflow-y-auto lg:overflow-hidden">
              <div
                className="grid grid-cols-1 lg:grid-cols-2 lg:h-full"
                style={{ gap: '1px', background: '#1e1e1e' }}
              >
                <SectionCard
                  title="Price Map"
                  caption="Color: green = cheap · red = expensive (relative to current selection)"
                  className="h-[55vh] min-h-[350px] lg:h-full"
                >
                  {isLoading ? (
                    <div className="h-full bg-surface animate-pulse" />
                  ) : (
                    <ListingMap listings={listings} />
                  )}
                </SectionCard>

                <SectionCard
                  title="Price / m² Distribution"
                  caption="Histogram of price per m² across filtered listings"
                  className="h-[40vh] min-h-[280px] lg:h-full"
                >
                  {isLoading ? (
                    <div className="h-full bg-surface animate-pulse" />
                  ) : (
                    <PriceHistogram listings={listings} />
                  )}
                </SectionCard>
              </div>
            </div>
          )}
        </>
      ) : (
        <OpportunitiesPage />
      )}
    </div>
  )
}
