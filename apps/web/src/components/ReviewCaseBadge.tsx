import { Badge } from './Badge'

const CASE_STATUS_META: Record<
  string,
  { label: string; variant: 'default' | 'success' | 'warning' | 'danger' | 'info' }
> = {
  new: { label: 'New', variant: 'info' },
  under_review: { label: 'Under Review', variant: 'info' },
  clarification_requested: { label: 'Clarification Requested', variant: 'warning' },
  response_received: { label: 'Response Received', variant: 'warning' },
  resolved: { label: 'Resolved', variant: 'success' },
  unsubstantiated: { label: 'Unsubstantiated', variant: 'default' },
  escalated: { label: 'Escalated', variant: 'danger' },
}

export function getCaseStatusMeta(status: string) {
  return CASE_STATUS_META[status] ?? { label: status.replace(/_/g, ' '), variant: 'default' as const }
}

export function ReviewCaseStatusBadge({ status }: { status: string }) {
  const meta = getCaseStatusMeta(status)
  return <Badge label={meta.label} variant={meta.variant} />
}

const EVENT_TYPE_LABELS: Record<
  string,
  { label: string; variant: 'default' | 'success' | 'warning' | 'danger' | 'info' }
> = {
  assigned: { label: 'Case Assigned', variant: 'info' },
  review_started: { label: 'Review Started', variant: 'info' },
  clarification_requested: { label: 'Clarification Requested', variant: 'warning' },
  ngo_response: { label: 'NGO Clarification Response', variant: 'info' },
  note: { label: 'Internal Institutional Note', variant: 'default' },
  resolved: { label: 'Resolved', variant: 'success' },
  unsubstantiated: { label: 'Marked Unsubstantiated', variant: 'default' },
  escalated: { label: 'Escalated', variant: 'danger' },
}

export function ReviewEventBadge({ eventType }: { eventType: string }) {
  const meta = EVENT_TYPE_LABELS[eventType] ?? {
    label: eventType.replace(/_/g, ' '),
    variant: 'default' as const,
  }
  return <Badge label={meta.label} variant={meta.variant} />
}
