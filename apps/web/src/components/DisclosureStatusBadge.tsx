import { Badge } from '@/components/Badge'

const STATUS_META: Record<
  string,
  { label: string; variant: 'default' | 'success' | 'warning' | 'danger' | 'info' }
> = {
  draft: { label: 'Draft', variant: 'default' },
  submitted: { label: 'Submitted for Moderation', variant: 'info' },
  returned: { label: 'Returned for Correction', variant: 'warning' },
  published: { label: 'Published', variant: 'success' },
  superseded: { label: 'Superseded', variant: 'default' },
  retracted: { label: 'Retracted', variant: 'danger' },
}

export function DisclosureStatusBadge({ status }: { status: string }) {
  const meta = STATUS_META[status] ?? { label: status, variant: 'default' as const }
  return <Badge label={meta.label} variant={meta.variant} />
}
