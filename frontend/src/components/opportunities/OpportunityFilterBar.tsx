import { useQuery } from '@tanstack/react-query'
import { citiesQueryKey, districtsQueryKey, fetchCities, fetchDistricts } from '../../api/queries'
import { MultiSelect } from '../layout/FilterBar'
import type { OpportunityFilters } from '../../types/listing'

const DISPOSITIONS = [
  '1+kk', '1+1', '2+kk', '2+1', '3+kk', '3+1',
  '4+kk', '4+1', '5+kk', '5+1', '6+', 'atypický',
]

interface Props {
  filters: OpportunityFilters
  onChange: (f: OpportunityFilters) => void
}

export default function OpportunityFilterBar({ filters, onChange }: Props) {
  const { data: citiesData } = useQuery({
    queryKey: citiesQueryKey(),
    queryFn: fetchCities,
    staleTime: 5 * 60 * 1000,
  })

  const { data: districtsData } = useQuery({
    queryKey: districtsQueryKey(filters.selectedCities),
    queryFn: () => fetchDistricts(filters.selectedCities),
    staleTime: 5 * 60 * 1000,
  })

  const cities = citiesData?.cities ?? []
  const districts = districtsData?.districts ?? []

  const handleCitySelect = (e: React.ChangeEvent<HTMLSelectElement>) => {
    const selectedCities = Array.from(e.target.selectedOptions).map((o) => o.value)
    onChange({ ...filters, selectedCities, selectedDistricts: [] })
  }

  const handleDistrictSelect = (e: React.ChangeEvent<HTMLSelectElement>) => {
    onChange({
      ...filters,
      selectedDistricts: Array.from(e.target.selectedOptions).map((o) => o.value),
    })
  }

  const handleDispositionSelect = (e: React.ChangeEvent<HTMLSelectElement>) => {
    onChange({
      ...filters,
      selectedDispositions: Array.from(e.target.selectedOptions).map((o) => o.value),
    })
  }

  const handleMinScoreChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    onChange({ ...filters, minScore: Number(e.target.value) })
  }

  const handleMaxDaysChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const val = e.target.value === '' ? null : Number(e.target.value)
    onChange({ ...filters, maxDaysOnMarket: val })
  }

  return (
    <div className="border-b border-border bg-surface px-6 py-4 flex-shrink-0">
      <div className="flex gap-8 items-start flex-wrap">

        <MultiSelect
          label="City"
          options={cities}
          value={filters.selectedCities}
          onChange={handleCitySelect}
          onClear={() => onChange({ ...filters, selectedCities: [], selectedDistricts: [] })}
        />

        {districts.length > 0 && (
          <MultiSelect
            label="District"
            options={districts}
            value={filters.selectedDistricts}
            onChange={handleDistrictSelect}
            onClear={() => onChange({ ...filters, selectedDistricts: [] })}
          />
        )}

        <MultiSelect
          label="Disposition"
          options={DISPOSITIONS}
          value={filters.selectedDispositions}
          onChange={handleDispositionSelect}
          onClear={() => onChange({ ...filters, selectedDispositions: [] })}
        />

        {/* Min value score slider */}
        <div className="flex flex-col gap-2 min-w-[200px]">
          <label className="font-mono text-xs tracking-widest uppercase text-muted">
            Min score
          </label>
          <div className="flex items-center gap-3">
            <input
              type="range"
              min={0}
              max={100}
              step={5}
              value={filters.minScore}
              onChange={handleMinScoreChange}
              className="flex-1"
            />
            <span className="font-mono text-xs text-accent w-8 text-right flex-shrink-0">
              {filters.minScore}
            </span>
          </div>
        </div>

        {/* Max days on market */}
        <div className="flex flex-col gap-2 min-w-[140px]">
          <label className="font-mono text-xs tracking-widest uppercase text-muted">
            Max days
          </label>
          <div className="flex items-center gap-2">
            <input
              type="number"
              min={1}
              placeholder="any"
              value={filters.maxDaysOnMarket ?? ''}
              onChange={handleMaxDaysChange}
              className="bg-background border border-border text-text font-mono text-xs px-2 py-1 w-20 outline-none focus:border-accent"
            />
            {filters.maxDaysOnMarket != null && (
              <button
                onClick={() => onChange({ ...filters, maxDaysOnMarket: null })}
                className="font-mono text-xs text-muted hover:text-accent"
              >
                clear
              </button>
            )}
          </div>
        </div>

      </div>
    </div>
  )
}
