export function ReportingPeriodLabel({
  startDate,
  endDate,
  label,
}: {
  startDate?: string | null
  endDate?: string | null
  label?: string
}) {
  const display =
    label ??
    (startDate && endDate
      ? `${startDate} to ${endDate}`
      : startDate
        ? `From ${startDate}`
        : endDate
          ? `Through ${endDate}`
          : 'Reporting period not specified')

  return (
    <span className="inline-flex items-center gap-1 text-xs text-text-secondary">
      <span className="font-medium text-text-primary">Reporting period:</span>
      <span>{display}</span>
    </span>
  )
}
