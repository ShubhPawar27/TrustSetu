import type { ReactNode } from 'react'

export interface TableColumn<T> {
  key: string
  header: string
  align?: 'left' | 'right'
  render: (row: T) => ReactNode
}

interface DataTableProps<T> {
  caption: string
  unitLabel?: string
  periodLabel?: string
  columns: Array<TableColumn<T>>
  rows: T[]
  keyExtractor: (row: T) => string
  emptyMessage?: string
}

export function DataTable<T>({
  caption,
  unitLabel,
  periodLabel,
  columns,
  rows,
  keyExtractor,
  emptyMessage = 'No records available.',
}: DataTableProps<T>) {
  if (rows.length === 0) {
    return (
      <div className="py-8 text-center text-sm text-text-muted border border-border-default rounded-lg bg-surface-subtle/50">
        {emptyMessage}
      </div>
    )
  }

  return (
    <div className="border border-border-default rounded-lg bg-surface-card overflow-hidden">
      {(unitLabel || periodLabel) && (
        <div className="px-4 py-2 bg-surface-subtle border-b border-border-default flex flex-wrap items-center justify-between gap-2 text-xs text-text-secondary">
          <span className="font-medium text-text-primary">{caption}</span>
          <div className="flex flex-wrap items-center gap-3 text-text-muted">
            {unitLabel && <span>Unit: {unitLabel}</span>}
            {periodLabel && <span>Period: {periodLabel}</span>}
          </div>
        </div>
      )}
      <div className="overflow-x-auto overscroll-x-contain" role="region" aria-label={`${caption} — scroll horizontally to view all columns`} tabIndex={0}>
        <table className="min-w-full divide-y divide-border-default text-sm">
          <caption className="sr-only">{caption}</caption>
          <thead className="bg-surface-subtle/70">
            <tr>
              {columns.map((col) => (
                <th
                  key={col.key}
                  scope="col"
                  className={`px-4 py-3 text-xs font-semibold text-text-secondary uppercase tracking-wider whitespace-nowrap ${
                    col.align === 'right' ? 'text-right' : 'text-left'
                  }`}
                >
                  {col.header}
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-border-default bg-surface-card">
            {rows.map((row) => (
              <tr
                key={keyExtractor(row)}
                className="even:bg-surface-subtle/30 hover:bg-brand-soft/50 focus-within:bg-brand-soft/50 transition-colors"
              >
                {columns.map((col) => (
                  <td
                    key={col.key}
                    className={`px-4 py-3 text-text-primary ${
                      col.align === 'right' ? 'text-right font-tabular whitespace-nowrap' : 'text-left'
                    }`}
                  >
                    {col.render(row)}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}
