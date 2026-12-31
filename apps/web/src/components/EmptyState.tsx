interface EmptyStateProps {
  title: string
  description?: string
}
export function EmptyState({ title, description }: EmptyStateProps) {
  return (
    <div className="rounded-lg border border-dashed border-border-default bg-surface-card px-4 py-10 text-center text-text-secondary" role="status">
      <p className="text-h4 font-medium text-text-secondary">{title}</p>
      {description && <p className="mx-auto mt-2 max-w-prose text-sm leading-6">{description}</p>}
    </div>
  )
}
