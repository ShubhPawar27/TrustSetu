import { getSourceStatusLabel } from "@/lib/permissions"

interface SourceBadgeProps {
  status: string
}

const statusColors: Record<string, string> = {
  NGO_SUBMITTED: "bg-blue-50 text-info border-info/20",
  REVIEWED_FOR_CONSISTENCY: "bg-green-50 text-success border-success/20",
  EXTERNAL_SOURCE_OBSERVED: "bg-purple-50 text-purple-700 border-purple-200",
  NOT_ASSESSED: "bg-surface-subtle text-text-muted border-border-default",
  NOT_APPLICABLE: "bg-surface-subtle text-text-muted border-border-default",
}

export function SourceBadge({ status }: SourceBadgeProps) {
  const color = statusColors[status] ?? "bg-surface-subtle text-text-muted"
  return (
    <span className={`inline-flex items-center px-2 py-0.5 rounded border text-xs font-medium ${color}`}
          title="Source verification status">
      {getSourceStatusLabel(status)}
    </span>
  )
}
