import type { PublicSnapshotItemView } from '@/features/janvishwas/types'
import { formatINR } from '@/lib/permissions'
import { SourceStatusLabel } from './SourceStatusLabel'

function FinancialTile({
  title,
  meaning,
  item,
  periodLabel,
}: {
  title: string
  meaning: string
  item?: PublicSnapshotItemView
  periodLabel: string
}) {
  const hasExplicitAmount = item != null && item.amount_value != null
  return (
    <div className="rounded-lg border border-border-default bg-surface-card p-4 space-y-2">
      <div>
        <p className="text-xs font-semibold uppercase tracking-wide text-text-muted">{title}</p>
        <p className="text-xs text-text-secondary mt-0.5">{meaning}</p>
      </div>

      <p className="text-h2 font-semibold font-tabular text-text-primary">
        {hasExplicitAmount ? formatINR(item.amount_value) : 'Not available'}
      </p>

      <div className="pt-2 border-t border-border-default space-y-1 text-xs text-text-muted">
        <p>Currency: {item?.currency ?? 'INR'} · {periodLabel}</p>
        {item ? (
          <div className="flex flex-wrap items-center gap-2">
            <SourceStatusLabel status={item.source_status} />
            <span>{item.source_name} ({item.source_date})</span>
          </div>
        ) : (
          <SourceStatusLabel status="NOT_AVAILABLE" />
        )}
      </div>
    </div>
  )
}

export function PublicFinancialSummary({
  funding,
  expenditure,
  periodLabel,
}: {
  funding: PublicSnapshotItemView[]
  expenditure: PublicSnapshotItemView[]
  periodLabel: string
}) {
  const awardItem = funding.find((f) => f.item_type === 'funding_award')
  const receiptItem = funding.find((f) => f.item_type === 'funding_receipt')
  const expTotalItem = expenditure.find((e) => e.item_type === 'expenditure_total')

  return (
    <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
      <FinancialTile
        title="Grant Awarded (Approved)"
        meaning="Sanctioned grant commitment approved for public disclosure — distinct from cash received."
        item={awardItem}
        periodLabel={periodLabel}
      />
      <FinancialTile
        title="Actual Funding Received"
        meaning="Funds recorded as actually disbursed/received during the reporting scope."
        item={receiptItem}
        periodLabel={periodLabel}
      />
      <FinancialTile
        title="Recognized Expenditure"
        meaning="Posted programme expenditure disclosed from verified organizational totals."
        item={expTotalItem}
        periodLabel={periodLabel}
      />
    </div>
  )
}
