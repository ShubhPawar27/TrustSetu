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
import type { FinancialChartDatum, FinancialChartSeries } from '@/components/FinancialChart'
import type { PublicSnapshotItemView } from '@/features/janvishwas/types'
import { formatINR } from '@/lib/permissions'
import { AccessibleChartTable } from './AccessibleChartTable'
import { SourceStatusLabel } from './SourceStatusLabel'

const SERIES: FinancialChartSeries[] = [
  { key: 'amount', label: 'Reported Expenditure (INR)', color: '#315F86' },
]

export function PublicExpenditureChart({
  expenditure,
  periodLabel,
}: {
  expenditure: PublicSnapshotItemView[]
  periodLabel: string
}) {
  const [showTable, setShowTable] = useState(false)

  const numericItems = expenditure.filter((item) => item.amount_value != null)
  const categoryItems = numericItems.filter((item) => item.item_type === 'expenditure_category')
  const chartSource = categoryItems.length > 0 ? categoryItems : numericItems

  if (expenditure.length === 0) {
    return (
      <div className="rounded-lg border border-border-default bg-surface-subtle/40 p-5 text-sm text-text-secondary">
        No published expenditure information is available for this reporting period.
      </div>
    )
  }

  const tableData: FinancialChartDatum[] = chartSource.map((item) => ({
    name: item.label,
    amount: item.amount_value!,
  }))
  const chartRows = chartSource.map((item) => ({
    name: item.label,
    amount: Number(item.amount_value!),
  }))

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-h4 font-semibold text-text-primary">
            {categoryItems.length > 0
              ? 'Published Expenditure by Disclosed Category'
              : 'Published Expenditure Summary'}
          </h3>
          <p className="text-xs text-text-muted">
            Unit: INR (₹) · Reporting period: {periodLabel}
            {categoryItems.length > 0 &&
              ' · Category items represent disclosed snapshot lines only and may not total 100% of expenditure.'}
          </p>
        </div>
        {chartSource.length > 0 && (
          <button
            type="button"
            onClick={() => setShowTable((v) => !v)}
            className="px-3 py-1 rounded border border-border-default bg-surface-card text-xs font-medium text-link hover:underline"
          >
            {showTable ? 'Show bar chart' : 'View data table'}
          </button>
        )}
      </div>

      {!showTable && chartRows.length > 0 && (
        <div
          className="h-60 w-full"
          role="img"
          aria-label="Published expenditure breakdown bar chart in INR"
        >
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartRows} margin={{ top: 10, right: 16, left: 16, bottom: 8 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#D9E1DF" />
              <XAxis dataKey="name" tick={{ fontSize: 11, fill: '#4D5D64' }} />
              <YAxis
                domain={[0, 'auto']}
                tick={{ fontSize: 11, fill: '#4D5D64' }}
                tickFormatter={(v: number) =>
                  new Intl.NumberFormat('en-IN', {
                    notation: 'compact',
                    compactDisplay: 'short',
                  }).format(v)
                }
              />
              <Tooltip formatter={(val: number | string) => formatINR(String(val))} />
              <Legend wrapperStyle={{ fontSize: '12px' }} />
              <Bar dataKey="amount" name="Reported Expenditure (INR)" fill="#315F86" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      {chartSource.length > 0 && (
        <AccessibleChartTable
          title="Published Expenditure Breakdown"
          unitLabel="INR (₹)"
          periodLabel={periodLabel}
          data={tableData}
          series={SERIES}
          visible={showTable}
        />
      )}

      <div className="divide-y divide-border-default border border-border-default rounded-lg bg-surface-card">
        {expenditure.map((item, idx) => (
          <div key={idx} className="p-3 flex flex-wrap items-center justify-between gap-3">
            <div className="space-y-1">
              <p className="text-sm font-medium text-text-primary">{item.label}</p>
              <div className="flex flex-wrap items-center gap-2 text-xs text-text-muted">
                <SourceStatusLabel status={item.source_status} />
                <span>{item.source_name} ({item.source_date})</span>
              </div>
            </div>
            <span className="text-sm font-semibold font-tabular text-text-primary">
              {item.amount_value != null ? formatINR(item.amount_value) : 'Not available'}
            </span>
          </div>
        ))}
      </div>
    </div>
  )
}
