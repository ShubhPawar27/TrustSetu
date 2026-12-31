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
  { key: 'amount', label: 'Disclosed Amount (INR)', color: '#16675B' },
]

export function PublicFundingChart({
  funding,
  expenditure,
  periodLabel,
}: {
  funding: PublicSnapshotItemView[]
  expenditure: PublicSnapshotItemView[]
  periodLabel: string
}) {
  const [showTable, setShowTable] = useState(false)

  // Include ONLY explicitly disclosed numeric amounts (never coerce missing values to 0)
  const disclosedItems: Array<{ label: string; item: PublicSnapshotItemView }> = []
  for (const item of funding) {
    if (item.amount_value != null) {
      const prefix =
        item.item_type === 'funding_award'
          ? 'Awarded'
          : item.item_type === 'funding_receipt'
            ? 'Received'
            : 'Funding'
      disclosedItems.push({ label: `${prefix}: ${item.label}`, item })
    }
  }
  for (const item of expenditure) {
    if (item.item_type === 'expenditure_total' && item.amount_value != null) {
      disclosedItems.push({ label: `Spent: ${item.label}`, item })
    }
  }

  if (disclosedItems.length === 0) {
    return (
      <div className="rounded-lg border border-border-default bg-surface-subtle/40 p-5 text-sm text-text-secondary">
        No numeric funding summary items are available in this published snapshot. Missing figures are
        intentionally omitted rather than plotted as zero.
      </div>
    )
  }

  const tableData: FinancialChartDatum[] = disclosedItems.map((entry) => ({
    name: entry.label,
    amount: entry.item.amount_value!,
  }))
  const chartRows = disclosedItems.map((entry) => ({
    name: entry.label,
    amount: Number(entry.item.amount_value!),
  }))

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-h4 font-semibold text-text-primary">
            Approved Grant Awarded vs. Funds Received vs. Recognized Expenditure
          </h3>
          <p className="text-xs text-text-muted">
            Unit: INR (₹) · Reporting period: {periodLabel} · Note: Award commitments are distinct
            from actual cash received.
          </p>
        </div>
        <button
          type="button"
          onClick={() => setShowTable((v) => !v)}
          className="px-3 py-1 rounded border border-border-default bg-surface-card text-xs font-medium text-link hover:underline"
        >
          {showTable ? 'Show bar chart' : 'View data table'}
        </button>
      </div>

      {!showTable && (
        <div
          className="h-64 w-full"
          role="img"
          aria-label="Comparison bar chart of approved grant award, funding received, and recognized expenditure in INR"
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
              <Bar dataKey="amount" name="Disclosed Amount (INR)" fill="#16675B" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}

      <AccessibleChartTable
        title="Published Funding vs. Expenditure Comparison"
        unitLabel="INR (₹)"
        periodLabel={periodLabel}
        data={tableData}
        series={SERIES}
        visible={showTable}
      />

      {/* Itemized source & status list */}
      <div className="divide-y divide-border-default border border-border-default rounded-lg bg-surface-card">
        {disclosedItems.map((entry, idx) => (
          <div key={idx} className="p-3 flex flex-wrap items-center justify-between gap-3">
            <div className="space-y-1">
              <p className="text-sm font-medium text-text-primary">{entry.item.label}</p>
              <div className="flex flex-wrap items-center gap-2 text-xs text-text-muted">
                <SourceStatusLabel status={entry.item.source_status} />
                <span>{entry.item.source_name} ({entry.item.source_date})</span>
              </div>
            </div>
            <span className="text-sm font-semibold font-tabular text-text-primary">
              {formatINR(entry.item.amount_value)}
            </span>
          </div>
        ))}
      </div>
    </div>
  )
}
