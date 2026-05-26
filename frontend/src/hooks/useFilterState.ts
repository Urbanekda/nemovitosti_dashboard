import { useEffect, useState } from 'react'
import type { FilterState, PriceRangeResponse } from '../types/listing'
import { useDebounce } from './useDebounce'

export function useFilterState(priceRange: PriceRangeResponse | undefined): {
  filters: FilterState
  // Immediate (non-debounced) price range for slider visual feedback
  pricePerSqmRangeImmediate: [number, number]
  setSelectedCities: (cities: string[]) => void
  setSelectedDistricts: (districts: string[]) => void
  setPricePerSqmRange: (range: [number, number]) => void
} {
  const [selectedCities, setSelectedCities] = useState<string[]>([])
  const [selectedDistricts, setSelectedDistricts] = useState<string[]>([])
  const [pricePerSqmRange, setPricePerSqmRange] = useState<[number, number]>([0, Infinity])

  // Initialise slider bounds once the price-range query resolves
  useEffect(() => {
    if (priceRange) {
      setPricePerSqmRange([priceRange.min_price_per_sqm, priceRange.max_price_per_sqm])
    }
  }, [priceRange])

  // Debounced price range drives the API query key — slider drags no longer
  // fire a new request on every pixel.
  const debouncedPriceRange = useDebounce(pricePerSqmRange, 350)

  // Reset district selection whenever the city filter changes
  const handleCitiesChange = (cities: string[]) => {
    setSelectedCities(cities)
    setSelectedDistricts([])
  }

  return {
    filters: {
      selectedCities,
      selectedDistricts,
      pricePerSqmRange: debouncedPriceRange,
    },
    pricePerSqmRangeImmediate: pricePerSqmRange,
    setSelectedCities: handleCitiesChange,
    setSelectedDistricts,
    setPricePerSqmRange,
  }
}
