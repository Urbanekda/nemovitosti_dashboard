import { useState } from 'react'
import { useQuery } from '@tanstack/react-query'
import { fetchOpportunities, opportunitiesQueryKey } from '../api/queries'
import type { OpportunityFilters } from '../types/listing'
import OpportunityFilterBar from '../components/opportunities/OpportunityFilterBar'
import OpportunityCard from '../components/opportunities/OpportunityCard'

const DEFAULT_FILTERS: OpportunityFilters = {
  selectedCities: [],
  selectedDistricts: [],
  minScore: 0,
  selectedDispositions: [],
  maxDaysOnMarket: null,
}

export default function OpportunitiesPage() {
  const [filters, setFilters] = useState<OpportunityFilters>(DEFAULT_FILTERS)

  const { data, isLoading, isError } = useQuery({
    queryKey: opportunitiesQueryKey(filters),
    queryFn: () => fetchOpportunities(filters),
    staleTime: 5 * 60 * 1000,
  })

  const items = data?.items ?? []

  return (
    <div className="flex flex-col flex-1 min-h-0 overflow-hidden">
      <OpportunityFilterBar filters={filters} onChange={setFilters} />

      <div className="flex-1 overflow-y-auto px-6 py-4">
        {isError && (
          <p className="font-mono text-xs text-muted">
            failed to load opportunities — is the API running and has the gold pipeline been run?
          </p>
        )}

        {isLoading && (
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-px bg-border">
            {Array.from({ length: 6 }).map((_, i) => (
              <div key={i} className="bg-surface h-52 animate-pulse" />
            ))}
          </div>
        )}

        {!isLoading && !isError && items.length === 0 && (
          <p className="font-mono text-xs text-muted">
            no opportunities match current filters
          </p>
        )}

        {!isLoading && !isError && items.length > 0 && (
          <>
            <p className="font-mono text-xs text-muted mb-4">
              {items.length} opportunities
              {data?.snapshot_date && (
                <> · snapshot <span className="text-text">{data.snapshot_date}</span></>
              )}
            </p>
            <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-px bg-border">
              {items.map((item) => (
                <OpportunityCard key={item.hash_id} item={item} />
              ))}
            </div>
          </>
        )}
      </div>
    </div>
  )
}
