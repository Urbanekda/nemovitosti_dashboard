import { useEffect, useState } from 'react'
import type { FilterState, PriceRangeResponse } from '../types/listing'

export function useFilterState(priceRange: PriceRangeResponse | undefined): {
  filters: FilterState
  setSelectedCities: (cities: string[]) => void
  setPricePerSqmRange: (range: [number, number]) => void
} {
  const [selectedCities, setSelectedCities] = useState<string[]>([])
  const [pricePerSqmRange, setPricePerSqmRange] = useState<[number, number]>([0, Infinity])

  useEffect(() => {
    if (priceRange) {
      setPricePerSqmRange([priceRange.min_price_per_sqm, priceRange.max_price_per_sqm])
    }
  }, [priceRange])

  return {
    filters: { selectedCities, pricePerSqmRange },
    setSelectedCities,
    setPricePerSqmRange,
  }
}
