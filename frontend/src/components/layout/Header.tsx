import type { Page } from '../../types/listing'
import PipelineTrigger from './PipelineTrigger'

interface Props {
  snapshotDate: string | null
  listingCount: number
  activePage: Page
  onPageChange: (page: Page) => void
}

export default function Header({ snapshotDate, listingCount, activePage, onPageChange }: Props) {
  return (
    <header className="border-b border-border px-6 py-4 flex items-baseline justify-between flex-shrink-0">
      <div className="flex items-baseline gap-6">
        <h1 className="font-mono text-lg font-bold tracking-[0.2em] uppercase text-text">
          SREALITY<span className="text-accent">.</span>MARKET
        </h1>

        <nav className="flex gap-1">
          {(['market', 'opportunities'] as Page[]).map((page) => (
            <button
              key={page}
              onClick={() => onPageChange(page)}
              className={[
                'font-mono text-xs tracking-widest uppercase px-3 py-1 border transition-colors',
                activePage === page
                  ? 'border-accent text-accent'
                  : 'border-transparent text-muted hover:text-text',
              ].join(' ')}
            >
              {page}
            </button>
          ))}
        </nav>

        {listingCount > 0 && (
          <span className="font-mono text-xs text-muted">
            {listingCount.toLocaleString('cs-CZ')} listings
          </span>
        )}
      </div>
      <div className="flex items-baseline gap-4">
        {snapshotDate && (
          <span className="font-mono text-xs text-muted">
            snapshot <span className="text-text">{snapshotDate}</span>
          </span>
        )}
        <PipelineTrigger />
      </div>
    </header>
  )
}
