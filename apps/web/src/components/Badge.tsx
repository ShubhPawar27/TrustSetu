interface BadgeProps {
  label: string
  variant?: "default" | "success" | "warning" | "danger" | "info"
}
const variantClasses = {
  default: "bg-surface-subtle text-text-secondary",
  success: "bg-green-50 text-success border border-success/20",
  warning: "bg-yellow-50 text-warning border border-warning/20",
  danger: "bg-red-50 text-danger border border-danger/20",
  info: "bg-blue-50 text-info border border-info/20",
}
export function Badge({ label, variant = "default" }: BadgeProps) {
  return (
    <span className={`inline-flex max-w-full break-words leading-5 items-center px-2 py-0.5 rounded text-xs font-medium ${variantClasses[variant]}`}>
      {label}
    </span>
  )
}
