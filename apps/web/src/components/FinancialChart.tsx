import { useState } from 'react'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { formatINR } from '@/lib/permissions'

export interface FinancialChartSeries {
  key: string
  label: string
  color: string
}

export interface FinancialChartDatum {
  name: string
  [seriesKey: string]: string | number | null
}

interface FinancialChartProps {
  title: string
  unitLabel?: string
  periodLabel?: string
  data: FinancialChartDatum[]
  series: FinancialChartSeries[]
  emptyMessage?: string
}

export function FinancialChart({
  title,
  unitLabel = 'INR (₹)',
  periodLabel,
  data,
  series,
  emptyMessage = 'No financial records available to visualize.',
}: FinancialChartProps) {
  const [showTable, setShowTable] = useState(false)

  if (data.length === 0) {
    return (
      <div className="p-6 text-center text-sm text-text-muted border border-border-default rounded-lg bg-surface-subtle/40">
        {emptyMessage}
      </div>
    )
  }

  // Convert string values only at chart render boundary; preserve original strings for accessible table
  const chartRows = data.map((row) => {
    const parsed: Record<string, string | number | null> = { name: row.name }
    for (const s of series) {
      const raw = row[s.key]
      parsed[s.key] = raw == null ? null : Number(raw)
    }
    return parsed
  })

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-h4 font-semibold text-text-primary">{title}</h3>
          <p className="text-xs text-text-muted">
            Unit: {unitLabel}
            {periodLabel ? ` · Period: ${periodLabel}` : ''}
          </p>
        </div>
        <button
          type="button"
          aria-pressed={showTable}
          onClick={() => setShowTable((prev) => !prev)}
          className="text-xs font-medium text-link hover:underline px-2 py-1 rounded border border-border-default bg-surface-card"
        >
          {showTable ? 'View chart' : 'View data table'}
        </button>
      </div>

      {!showTable ? (
        <div className="h-72 w-full" role="img" aria-label={`${title} bar chart in ${unitLabel}`}>
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartRows} margin={{ top: 10, right: 16, left: 16, bottom: 8 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--color-border-default)" />
              <XAxis dataKey="name" tick={{ fontSize: 12, fill: 'var(--color-text-secondary)' }} />
              <YAxis
                tick={{ fontSize: 12, fill: 'var(--color-text-secondary)' }}
                tickFormatter={(v: number) =>
                  new Intl.NumberFormat('en-IN', {
                    notation: 'compact',
                    compactDisplay: 'short',
                  }).format(v)
                }
              />
              <Tooltip
                formatter={(value: number | string) => formatINR(String(value))}
                contentStyle={{
                  backgroundColor: 'var(--color-surface-card)',
                  borderColor: 'var(--color-border-default)',
                  borderRadius: '6px',
                  fontSize: '12px',
                }}
              />
              <Legend wrapperStyle={{ fontSize: '12px' }} />
              {series.map((s) => (
                <Bar key={s.key} dataKey={s.key} name={s.label} fill={s.color} radius={[4, 4, 0, 0]} />
              ))}
            </BarChart>
          </ResponsiveContainer>
        </div>
      ) : null}

      {/* Accessible data table always available (toggled visually or screen-reader accessible) */}
      <div className={showTable ? 'overflow-x-auto border border-border-default rounded-lg' : 'sr-only'}>
        <table className="min-w-full divide-y divide-border-default text-xs">
          <caption>
            {title} ({unitLabel})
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
                    {formatINR(row[s.key] == null ? null : String(row[s.key]))}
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
