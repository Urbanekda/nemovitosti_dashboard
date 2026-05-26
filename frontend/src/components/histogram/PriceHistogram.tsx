import { useMemo } from 'react'
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  type TooltipProps,
} from 'recharts'
import { formatCzkPerSqm } from '../../lib/formatters'
import type { ListingPoint } from '../../types/listing'

const NUM_BINS = 40

interface BinDatum {
  binStart: number
  binEnd: number
  count: number
  label: string
}

function buildBins(listings: ListingPoint[]): BinDatum[] {
  const prices = listings
    .map((l) => l.price_per_sqm)
    .filter((p): p is number => p != null && p > 0)

  if (prices.length === 0) return []

  const min = Math.min(...prices)
  const max = Math.max(...prices)
  if (min === max) return []

  const binWidth = (max - min) / NUM_BINS
  const bins: BinDatum[] = Array.from({ length: NUM_BINS }, (_, i) => ({
    binStart: min + i * binWidth,
    binEnd: min + (i + 1) * binWidth,
    count: 0,
    label: formatCzkPerSqm(min + i * binWidth),
  }))

  for (const price of prices) {
    const idx = Math.min(Math.floor((price - min) / binWidth), NUM_BINS - 1)
    bins[idx].count++
  }

  return bins
}

function CustomTooltip({ active, payload }: TooltipProps<number, string>) {
  if (!active || !payload?.length) return null
  const bin = payload[0].payload as BinDatum
  return (
    <div className="bg-surface border border-border px-3 py-2 font-mono text-xs">
      <div className="text-muted">
        {formatCzkPerSqm(bin.binStart)} — {formatCzkPerSqm(bin.binEnd)}
      </div>
      <div className="text-accent font-semibold mt-1">{bin.count} listings</div>
    </div>
  )
}

interface Props {
  listings: ListingPoint[]
}

export default function PriceHistogram({ listings }: Props) {
  const bins = useMemo(() => buildBins(listings), [listings])

  if (bins.length === 0) {
    return (
      <div className="flex items-center justify-center h-full font-mono text-xs text-muted">
        no data
      </div>
    )
  }

  // Show every 8th label to avoid crowding
  const tickFormatter = (_: unknown, index: number) =>
    index % 8 === 0 ? bins[index]?.label ?? '' : ''

  return (
    <div className="w-full h-full p-4">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={bins} margin={{ top: 8, right: 8, bottom: 40, left: 8 }} barCategoryGap={1}>
          <CartesianGrid vertical={false} stroke="#1e1e1e" strokeDasharray="0" />
          <XAxis
            dataKey="label"
            tickFormatter={tickFormatter}
            tick={{ fill: '#4a4a4a', fontFamily: '"JetBrains Mono", monospace', fontSize: 10 }}
            axisLine={{ stroke: '#1e1e1e' }}
            tickLine={false}
            interval={0}
            angle={-40}
            textAnchor="end"
            height={48}
          />
          <YAxis
            tick={{ fill: '#4a4a4a', fontFamily: '"JetBrains Mono", monospace', fontSize: 10 }}
            axisLine={{ stroke: '#1e1e1e' }}
            tickLine={false}
            width={40}
            label={{
              value: 'count',
              angle: -90,
              position: 'insideLeft',
              style: { fill: '#4a4a4a', fontFamily: '"JetBrains Mono", monospace', fontSize: 10 },
              offset: 12,
            }}
          />
          <Tooltip content={<CustomTooltip />} cursor={{ fill: '#1e1e1e' }} />
          <Bar dataKey="count" fill="#39ff14" opacity={0.8} radius={0} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  )
}
