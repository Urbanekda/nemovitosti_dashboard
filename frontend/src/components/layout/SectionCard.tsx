import type { ReactNode } from 'react'

interface Props {
  title: string
  caption?: string
  children: ReactNode
  className?: string
}

export default function SectionCard({ title, caption, children, className = '' }: Props) {
  return (
    <div className={`bg-surface border border-border flex flex-col ${className}`}>
      <div className="px-4 py-3 border-b border-border flex-shrink-0">
        <span className="font-mono text-xs font-semibold tracking-widest uppercase text-accent">
          {title}
        </span>
        {caption && (
          <p className="font-mono text-xs text-muted mt-0.5">{caption}</p>
        )}
      </div>
      <div className="flex-1 overflow-hidden">{children}</div>
    </div>
  )
}
