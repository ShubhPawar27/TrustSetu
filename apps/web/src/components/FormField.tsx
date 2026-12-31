import type {
  InputHTMLAttributes,
  ReactNode,
  SelectHTMLAttributes,
  TextareaHTMLAttributes,
} from 'react'

interface BaseFieldProps {
  label: string
  htmlFor: string
  required?: boolean
  error?: string | null
  hint?: string
}

function FieldWrapper({
  label,
  htmlFor,
  required,
  error,
  hint,
  children,
}: BaseFieldProps & { children: ReactNode }) {
  return (
    <div>
      <label
        htmlFor={htmlFor}
        className="block text-sm font-medium text-text-primary mb-1"
      >
        {label}{' '}
        {required && (
          <span aria-hidden="true" className="text-danger">
            *
          </span>
        )}
      </label>
      {children}
      {hint && !error && (
        <p id={`${htmlFor}-hint`} className="mt-1 text-xs text-text-muted">
          {hint}
        </p>
      )}
      {error && (
        <p
          id={`${htmlFor}-error`}
          role="alert"
          className="mt-1 text-xs text-danger font-medium"
        >
          {error}
        </p>
      )}
    </div>
  )
}

interface InputProps extends InputHTMLAttributes<HTMLInputElement> {
  label: string
  id: string
  error?: string | null
  hint?: string
  currencyPrefix?: boolean
}

export function Input({
  label,
  id,
  required,
  error,
  hint,
  currencyPrefix = false,
  className = '',
  ...rest
}: InputProps) {
  const describedBy = error
    ? `${id}-error`
    : hint
      ? `${id}-hint`
      : undefined

  return (
    <FieldWrapper label={label} htmlFor={id} required={required} error={error} hint={hint}>
      <div className="relative flex items-center">
        {currencyPrefix && (
          <span
            aria-hidden="true"
            className="inline-flex shrink-0 items-center px-3 min-h-[44px] rounded-l-md border border-r-0 border-border-default bg-surface-subtle text-text-secondary text-sm font-medium"
          >
            ₹ INR
          </span>
        )}
        <input
          id={id}
          required={required}
          aria-invalid={error ? 'true' : undefined}
          aria-describedby={describedBy}
          className={`block min-w-0 w-full min-h-[44px] px-3 py-2 text-base sm:text-sm text-text-primary bg-surface-card border ${
            error ? 'border-danger' : 'border-border-default'
          } ${currencyPrefix ? 'rounded-r-md font-tabular' : 'rounded-md'} focus:border-brand-primary focus:ring-1 focus:ring-brand-primary disabled:bg-surface-subtle disabled:text-text-muted disabled:cursor-not-allowed ${className}`}
          {...rest}
        />
      </div>
    </FieldWrapper>
  )
}

interface TextareaProps extends TextareaHTMLAttributes<HTMLTextAreaElement> {
  label: string
  id: string
  error?: string | null
  hint?: string
}

export function Textarea({
  label,
  id,
  required,
  error,
  hint,
  className = '',
  rows = 3,
  ...rest
}: TextareaProps) {
  const describedBy = error
    ? `${id}-error`
    : hint
      ? `${id}-hint`
      : undefined

  return (
    <FieldWrapper label={label} htmlFor={id} required={required} error={error} hint={hint}>
      <textarea
        id={id}
        rows={rows}
        required={required}
        aria-invalid={error ? 'true' : undefined}
        aria-describedby={describedBy}
        className={`block min-w-0 w-full px-3 py-2 text-base sm:text-sm text-text-primary bg-surface-card border ${
          error ? 'border-danger' : 'border-border-default'
        } rounded-md focus:border-brand-primary focus:ring-1 focus:ring-brand-primary disabled:bg-surface-subtle disabled:text-text-muted ${className}`}
        {...rest}
      />
    </FieldWrapper>
  )
}

interface SelectProps extends SelectHTMLAttributes<HTMLSelectElement> {
  label: string
  id: string
  error?: string | null
  hint?: string
  children: ReactNode
}

export function Select({
  label,
  id,
  required,
  error,
  hint,
  className = '',
  children,
  ...rest
}: SelectProps) {
  const describedBy = error
    ? `${id}-error`
    : hint
      ? `${id}-hint`
      : undefined

  return (
    <FieldWrapper label={label} htmlFor={id} required={required} error={error} hint={hint}>
      <select
        id={id}
        required={required}
        aria-invalid={error ? 'true' : undefined}
        aria-describedby={describedBy}
        className={`block min-w-0 w-full min-h-[44px] px-3 py-2 text-base sm:text-sm text-text-primary bg-surface-card border ${
          error ? 'border-danger' : 'border-border-default'
        } rounded-md focus:border-brand-primary focus:ring-1 focus:ring-brand-primary disabled:bg-surface-subtle disabled:text-text-muted ${className}`}
        {...rest}
      >
        {children}
      </select>
    </FieldWrapper>
  )
}
