import { formatCzk, formatCzkPerSqm, formatM2 } from '../../lib/formatters'
import type { ListingPoint } from '../../types/listing'

interface Props {
  listing: ListingPoint
}

export default function MapTooltip({ listing }: Props) {
  return (
    <div className="bg-surface border border-border font-mono text-xs min-w-[220px] pr-6">
      <div className="px-3 py-2 border-b border-border">
        <div className="text-accent font-semibold tracking-wide uppercase text-[10px]">
          {listing.listing_type ?? '—'}
        </div>
        <div className="text-text mt-0.5">
          {[listing.city, listing.district].filter(Boolean).join(', ') || '—'}
        </div>
      </div>

      <div className="px-3 py-2 space-y-1">
        {listing.disposition && (
          <Row label="type" value={listing.disposition} />
        )}
        {listing.size_m2 != null && (
          <Row label="size" value={formatM2(listing.size_m2)} />
        )}
        {listing.price != null && (
          <Row label="price" value={formatCzk(listing.price)} highlight />
        )}
        {listing.price_per_sqm != null && (
          <Row label="price/m²" value={formatCzkPerSqm(listing.price_per_sqm)} />
        )}
      </div>

      {listing.listing_url && (
        <div className="px-3 py-2 border-t border-border">
          <a
            href={listing.listing_url}
            target="_blank"
            rel="noopener noreferrer"
            className="text-accent hover:underline text-[10px] tracking-wide uppercase"
          >
            open listing →
          </a>
        </div>
      )}
    </div>
  )
}

function Row({ label, value, highlight = false }: { label: string; value: string; highlight?: boolean }) {
  return (
    <div className="flex justify-between gap-4">
      <span className="text-muted">{label}</span>
      <span className={highlight ? 'text-accent' : 'text-text'}>{value}</span>
    </div>
  )
}
