interface Props {
  label: string
  score: number | null
  weight: number
}

export default function ScoreBar({ label, score, weight }: Props) {
  const pct = score ?? 0
  const isNull = score === null
  return (
    <div className="flex items-center gap-2">
      <span className="font-mono text-[10px] text-muted w-16 flex-shrink-0 uppercase tracking-wide">
        {label}
      </span>
      <div className="flex-1 h-px bg-border relative">
        {!isNull && (
          <div
            className="absolute left-0 top-0 h-full bg-accent opacity-60"
            style={{ width: `${pct}%` }}
          />
        )}
      </div>
      <span className="font-mono text-[10px] text-text w-7 text-right flex-shrink-0">
        {isNull ? '—' : Math.round(pct)}
      </span>
      <span className="font-mono text-[10px] text-muted w-9 text-right flex-shrink-0">
        ×{Math.round(weight * 100)}%
      </span>
    </div>
  )
}
