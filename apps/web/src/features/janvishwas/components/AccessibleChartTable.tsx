import type { FinancialChartDatum, FinancialChartSeries } from '@/components/FinancialChart'
import { formatINR } from '@/lib/permissions'

export function AccessibleChartTable({
  title,
  unitLabel = 'INR (₹)',
  periodLabel,
  data,
  series,
  visible,
}: {
  title: string
  unitLabel?: string
  periodLabel?: string
  data: FinancialChartDatum[]
  series: FinancialChartSeries[]
  visible: boolean
}) {
  return (
    <div className={visible ? 'overflow-x-auto border border-border-default rounded-lg' : 'sr-only'}>
      <table className="min-w-full divide-y divide-border-default text-xs">
        <caption className="px-3 py-2 text-left text-xs text-text-secondary bg-surface-subtle/60">
          {title} — Unit: {unitLabel}
          {periodLabel ? ` · Period: ${periodLabel}` : ''}
        </caption>
        <thead className="bg-surface-subtle">
          <tr>
            <th scope="col" className="px-3 py-2 text-left font-semibold text-text-secondary">
              Item
            </th>
            {series.map((s) => (
              <th
                key={s.key}
                scope="col"
                className="px-3 py-2 text-right font-semibold text-text-secondary"
              >
                {s.label}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-border-default bg-surface-card">
          {data.map((row) => (
            <tr key={String(row.name)}>
              <td className="px-3 py-2 text-text-primary font-medium">{row.name}</td>
              {series.map((s) => (
                <td key={s.key} className="px-3 py-2 text-right font-tabular text-text-primary">
                  {row[s.key] != null ? formatINR(String(row[s.key])) : 'Not available'}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
