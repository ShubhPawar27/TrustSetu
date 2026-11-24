interface LoadingSkeletonProps {
  className?: string
}
export function LoadingSkeleton({ className = "" }: LoadingSkeletonProps) {
  return (
    <div
      className={`animate-pulse bg-surface-subtle rounded ${className}`}
      role="presentation"
      aria-hidden="true"
    />
  )
}
