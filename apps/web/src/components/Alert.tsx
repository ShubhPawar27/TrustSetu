interface AlertProps {
  variant: 'success' | 'warning' | 'danger' | 'info'
  title?: string
  message: string
  onDismiss?: () => void
}

const alertStyles: Record<AlertProps['variant'], string> = {
  success: 'bg-green-50 border-success/30 text-success',
  warning: 'bg-amber-50 border-warning/30 text-warning',
  danger: 'bg-red-50 border-danger/30 text-danger',
  info: 'bg-blue-50 border-info/30 text-info',
}

export function Alert({ variant, title, message, onDismiss }: AlertProps) {
  return (
    <div
      role={variant === 'danger' ? 'alert' : 'status'}
      aria-live={variant === 'danger' ? 'assertive' : 'polite'}
      className={`rounded-lg border px-4 py-3 text-sm flex items-start justify-between gap-3 ${alertStyles[variant]}`}
    >
      <div>
        {title && <p className="font-semibold">{title}</p>}
        <p className={title ? 'mt-0.5' : ''}>{message}</p>
      </div>
      {onDismiss && (
        <button
          type="button"
          onClick={onDismiss}
          aria-label="Dismiss message"
          className="text-xs font-medium underline hover:opacity-80 flex-shrink-0"
        >
          Dismiss
        </button>
      )}
    </div>
  )
}
