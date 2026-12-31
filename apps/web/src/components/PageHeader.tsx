import type { ComponentPropsWithoutRef } from 'react'

export function PageHeader({ className = '', ...props }: ComponentPropsWithoutRef<'header'>) {
  return <header className={`page-header ${className}`} {...props} />
}
