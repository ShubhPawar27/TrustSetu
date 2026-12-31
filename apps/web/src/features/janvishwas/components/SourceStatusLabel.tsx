const STATUS_MAP: Record<string, { label: string; classes: string }> = {
  NGO_SUBMITTED: {
    label: 'NGO submitted',
    classes: 'bg-blue-50 text-info border-info/30',
  },
  REVIEWED_FOR_CONSISTENCY: {
    label: 'Reviewed for consistency',
    classes: 'bg-green-50 text-success border-success/30',
  },
  EXTERNAL_SOURCE_OBSERVED: {
    label: 'External source observed',
    classes: 'bg-purple-50 text-purple-800 border-purple-200',
  },
  API_RETRIEVED: {
    label: 'API retrieved',
    classes: 'bg-indigo-50 text-indigo-800 border-indigo-200',
  },
  NOT_AVAILABLE: {
    label: 'Not available',
    classes: 'bg-surface-subtle text-text-secondary border-border-default',
  },
  NOT_ASSESSED: {
    label: 'Not assessed',
    classes: 'bg-surface-subtle text-text-secondary border-border-default',
  },
  NOT_APPLICABLE: {
    label: 'Not applicable',
    classes: 'bg-surface-subtle text-text-secondary border-border-default',
  },
}

export function SourceStatusLabel({ status }: { status: string }) {
  const meta = STATUS_MAP[status] ?? {
    label: status,
    classes: 'bg-surface-subtle text-text-secondary border-border-default',
  }
  return (
    <span
      className={`inline-flex items-center px-2 py-0.5 rounded border text-xs font-medium ${meta.classes}`}
      title="Information source verification status"
    >
      {meta.label}
    </span>
  )
}
