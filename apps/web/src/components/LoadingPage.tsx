import { BrandMark, TRUSTSETU_TAGLINE } from '@/components/BrandMark'

export function LoadingPage() {
  return (
    <div
      className="min-h-screen flex items-center justify-center bg-surface-page px-4"
      role="status"
      aria-live="polite"
    >
      <div className="text-center flex flex-col items-center gap-4 max-w-sm">
        <BrandMark size="xl" vertical />
        <p className="text-xs font-medium text-text-secondary">{TRUSTSETU_TAGLINE}</p>
        <div className="flex items-center gap-2.5 mt-1">
          <div
            className="w-6 h-6 border-[3px] border-brand-primary border-t-brand-secondary rounded-full animate-spin"
            aria-hidden="true"
          />
          <span className="text-sm font-medium text-text-muted">Loading workspace…</span>
        </div>
      </div>
    </div>
  )
}
