interface Props {
  snapshotDate: string | null
  listingCount: number
}

export default function Header({ snapshotDate, listingCount }: Props) {
  return (
    <header className="border-b border-border px-6 py-4 flex items-baseline justify-between flex-shrink-0">
      <div className="flex items-baseline gap-6">
        <h1 className="font-mono text-lg font-bold tracking-[0.2em] uppercase text-text">
          SREALITY<span className="text-accent">.</span>MARKET
        </h1>
        {listingCount > 0 && (
          <span className="font-mono text-xs text-muted">
            {listingCount.toLocaleString('cs-CZ')} listings
          </span>
        )}
      </div>
      {snapshotDate && (
        <span className="font-mono text-xs text-muted">
          snapshot <span className="text-text">{snapshotDate}</span>
        </span>
      )}
    </header>
  )
}
