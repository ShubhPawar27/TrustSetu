import type { ReactNode } from 'react'

interface CardProps {
  title?: string
  subtitle?: string
  headerAction?: ReactNode
  children: ReactNode
  className?: string
}

export function Card({
  title,
  subtitle,
  headerAction,
  children,
  className = '',
}: CardProps) {
  return (
    <section
      className={`min-w-0 bg-surface-card rounded-lg border border-border-default shadow-sm ${className}`}
    >
      {(title || headerAction) && (
        <div className="px-4 sm:px-5 py-4 border-b border-border-default flex flex-wrap items-center justify-between gap-3">
          <div className="min-w-0 break-words">
            {title && (
              <h2 className="text-h4 font-semibold text-text-primary">{title}</h2>
            )}
            {subtitle && (
              <p className="text-xs text-text-muted mt-0.5">{subtitle}</p>
            )}
          </div>
          {headerAction && <div>{headerAction}</div>}
        </div>
      )}
      <div className="p-4 sm:p-5">{children}</div>
    </section>
  )
}
