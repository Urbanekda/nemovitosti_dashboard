import { formatCzkPerSqm } from '../../lib/formatters'

interface Props {
  cities: string[]
  selectedCities: string[]
  onCitiesChange: (cities: string[]) => void
  districts: string[]
  selectedDistricts: string[]
  onDistrictsChange: (districts: string[]) => void
  priceRange: [number, number]
  globalMin: number
  globalMax: number
  onPriceRangeChange: (range: [number, number]) => void
}

export default function FilterBar({
  cities,
  selectedCities,
  onCitiesChange,
  districts,
  selectedDistricts,
  onDistrictsChange,
  priceRange,
  globalMin,
  globalMax,
  onPriceRangeChange,
}: Props) {
  const handleCitySelect = (e: React.ChangeEvent<HTMLSelectElement>) => {
    onCitiesChange(Array.from(e.target.selectedOptions).map((o) => o.value))
  }

  const handleDistrictSelect = (e: React.ChangeEvent<HTMLSelectElement>) => {
    onDistrictsChange(Array.from(e.target.selectedOptions).map((o) => o.value))
  }

  const handleMinChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const val = Number(e.target.value)
    onPriceRangeChange([Math.min(val, priceRange[1]), priceRange[1]])
  }

  const handleMaxChange = (e: React.ChangeEvent<HTMLInputElement>) => {
    const val = Number(e.target.value)
    onPriceRangeChange([priceRange[0], Math.max(val, priceRange[0])])
  }

  const minPct = globalMax > globalMin ? ((priceRange[0] - globalMin) / (globalMax - globalMin)) * 100 : 0
  const maxPct = globalMax > globalMin ? ((priceRange[1] - globalMin) / (globalMax - globalMin)) * 100 : 100

  return (
    <div className="border-b border-border bg-surface px-6 py-4 flex-shrink-0">
      <div className="flex gap-8 items-start flex-wrap">

        {/* City */}
        <MultiSelect
          label="City"
          options={cities}
          value={selectedCities}
          onChange={handleCitySelect}
          onClear={() => onCitiesChange([])}
        />

        {/* District — only shown when districts are available */}
        {districts.length > 0 && (
          <MultiSelect
            label="District"
            options={districts}
            value={selectedDistricts}
            onChange={handleDistrictSelect}
            onClear={() => onDistrictsChange([])}
          />
        )}

        {/* Price / m² range */}
        <div className="flex flex-col gap-2 flex-1 min-w-[280px] max-w-[480px]">
          <label className="font-mono text-xs tracking-widest uppercase text-muted">
            Price / m²
          </label>

          <div className="flex justify-between font-mono text-xs text-text mb-1">
            <span>{formatCzkPerSqm(priceRange[0])}</span>
            <span>{formatCzkPerSqm(priceRange[1])}</span>
          </div>

          <div className="relative flex items-center h-5">
            <div className="absolute w-full h-px bg-border top-1/2 -translate-y-1/2" />
            <div
              className="absolute h-px bg-accent top-1/2 -translate-y-1/2"
              style={{ left: `${minPct}%`, right: `${100 - maxPct}%` }}
            />
            <input
              type="range"
              min={globalMin}
              max={globalMax}
              value={priceRange[0]}
              step={(globalMax - globalMin) / 200}
              onChange={handleMinChange}
              className="absolute w-full"
              style={{ zIndex: minPct > 90 ? 5 : 3 }}
            />
            <input
              type="range"
              min={globalMin}
              max={globalMax}
              value={priceRange[1]}
              step={(globalMax - globalMin) / 200}
              onChange={handleMaxChange}
              className="absolute w-full"
              style={{ zIndex: 4 }}
            />
          </div>

          <div className="flex justify-between font-mono text-xs text-muted">
            <span>{formatCzkPerSqm(globalMin)}</span>
            <span>{formatCzkPerSqm(globalMax)}</span>
          </div>
        </div>

      </div>
    </div>
  )
}

interface MultiSelectProps {
  label: string
  options: string[]
  value: string[]
  onChange: (e: React.ChangeEvent<HTMLSelectElement>) => void
  onClear: () => void
}

export function MultiSelect({ label, options, value, onChange, onClear }: MultiSelectProps) {
  return (
    <div className="flex flex-col gap-2 min-w-[160px]">
      <label className="font-mono text-xs tracking-widest uppercase text-muted">{label}</label>
      <select
        multiple
        value={value}
        onChange={onChange}
        size={Math.min(options.length, 5)}
        className="bg-background border border-border text-text font-mono text-xs px-2 py-1 outline-none focus:border-accent"
        style={{ scrollbarWidth: 'thin', scrollbarColor: '#1e1e1e #0a0a0a' }}
      >
        {options.map((opt) => (
          <option key={opt} value={opt}>
            {opt}
          </option>
        ))}
      </select>
      {value.length > 0 && (
        <button
          onClick={onClear}
          className="font-mono text-xs text-muted hover:text-accent text-left"
        >
          clear ({value.length})
        </button>
      )}
    </div>
  )
}
