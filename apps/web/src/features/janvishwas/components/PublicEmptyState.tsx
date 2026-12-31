export function PublicEmptyState({
  title,
  description,
  action,
}: {
  title: string
  description: string
  action?: React.ReactNode
}) {
  return (
    <div
      className="rounded-lg border border-border-default bg-surface-card p-8 text-center"
      role="status"
      aria-live="polite"
    >
      <h2 className="text-h4 font-semibold text-text-primary">{title}</h2>
      <p className="mt-1.5 text-sm text-text-secondary max-w-lg mx-auto">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  )
}
