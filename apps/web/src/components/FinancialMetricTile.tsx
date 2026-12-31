import { formatINR } from '@/lib/permissions'

interface FinancialMetricTileProps {
  label: string
  amount?: string | null
  countValue?: number | null
  subtitle?: string
  unavailableLabel?: string
  emphasis?: 'default' | 'primary' | 'warning' | 'info'
}

const emphasisBorder: Record<NonNullable<FinancialMetricTileProps['emphasis']>, string> = {
  default: 'border-border-default',
  primary: 'border-l-4 border-l-brand-primary border-border-default',
  warning: 'border-l-4 border-l-warning border-border-default',
  info: 'border-l-4 border-l-info border-border-default',
}

export function FinancialMetricTile({
  label,
  amount,
  countValue,
  subtitle,
  unavailableLabel = 'Not available',
  emphasis = 'default',
}: FinancialMetricTileProps) {
  const isCount = countValue !== undefined
  const formattedValue = isCount
    ? countValue === null
      ? unavailableLabel
      : countValue.toLocaleString('en-IN')
    : amount == null
      ? unavailableLabel
      : formatINR(amount)

  const isMissing = isCount ? countValue === null : amount == null

  return (
    <div
      className={`min-w-0 bg-surface-card rounded-lg border p-4 sm:p-5 shadow-sm ${emphasisBorder[emphasis]}`}
    >
      <p className="text-xs font-semibold text-text-secondary uppercase tracking-wider">
        {label}
      </p>
      <p
        className={`mt-3 break-words font-semibold font-tabular tracking-tight ${
          isMissing ? 'text-base text-text-muted italic' : 'text-xl sm:text-h2 text-text-primary'
        }`}
      >
        {formattedValue}
      </p>
      {subtitle && <p className="mt-1 text-xs text-text-muted">{subtitle}</p>}
    </div>
  )
}
