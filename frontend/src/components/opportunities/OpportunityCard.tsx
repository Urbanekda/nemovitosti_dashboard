import { formatCzk, formatCzkPerSqm, formatM2 } from '../../lib/formatters'
import ScoreBar from './ScoreBar'
import type { OpportunityItem } from '../../types/listing'

interface Props {
  item: OpportunityItem
}

export default function OpportunityCard({ item }: Props) {
  const score = item.value_score ?? 0
  const scoreColor =
    score >= 70 ? 'text-accent border-accent' : score >= 40 ? 'text-text border-border' : 'text-muted border-muted'

  const location = [item.city, item.district].filter(Boolean).join(' · ') || '—'

  return (
    <div className="bg-surface flex flex-col p-4 gap-3">
      <div className="flex justify-between items-start gap-3">
        <div className="min-w-0">
          <div className="font-mono text-[10px] text-muted uppercase tracking-widest truncate">
            {location}
          </div>
          <div className="font-mono text-sm text-text mt-0.5">
            {item.disposition ?? '—'}
            {item.size_m2 != null && (
              <span className="text-muted ml-2">{formatM2(item.size_m2)}</span>
            )}
          </div>
        </div>
        <div className={`font-mono text-xl font-bold border px-2 flex-shrink-0 ${scoreColor}`}>
          {item.value_score != null ? Math.round(item.value_score) : '—'}
        </div>
      </div>

      <div className="flex gap-4 font-mono text-xs flex-wrap">
        {item.price != null && (
          <span className="text-accent font-semibold">{formatCzk(item.price)}</span>
        )}
        {item.price_per_sqm != null && (
          <span className="text-muted">{formatCzkPerSqm(item.price_per_sqm)}</span>
        )}
        {item.days_on_market != null && (
          <span className="text-muted ml-auto">{item.days_on_market}d on market</span>
        )}
      </div>

      <div className="flex flex-col gap-1.5 border-t border-border pt-3">
        <ScoreBar label="price"     score={item.price_score}       weight={0.40} />
        <ScoreBar label="nearby"    score={item.nearby_score}      weight={0.20} />
        <ScoreBar label="trend"     score={item.trend_score}       weight={0.20} />
        <ScoreBar label="fresh"     score={item.freshness_score}   weight={0.15} />
        <ScoreBar label="type"      score={item.disposition_score} weight={0.05} />
      </div>

      {item.listing_url && (
        <a
          href={item.listing_url}
          target="_blank"
          rel="noopener noreferrer"
          className="font-mono text-[10px] uppercase tracking-widest text-accent hover:underline"
        >
          open listing →
        </a>
      )}
    </div>
  )
}
