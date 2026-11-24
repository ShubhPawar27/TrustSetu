interface EmptyStateProps {
  title: string
  description?: string
}
export function EmptyState({ title, description }: EmptyStateProps) {
  return (
    <div className="text-center py-12 text-text-muted" role="status">
      <p className="text-h4 font-medium text-text-secondary">{title}</p>
      {description && <p className="mt-1 text-sm">{description}</p>}
    </div>
  )
}
