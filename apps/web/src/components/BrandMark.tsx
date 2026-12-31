interface BrandMarkProps {
  /** Visual scale across headers, sidebars, login, and loading views. */
  size?: 'xs' | 'sm' | 'md' | 'lg' | 'xl'
  /** Optional secondary label (e.g. "JANVISHWAS Portal" or "NGO Workspace"). */
  subtitle?: string
  /** Display the official tagline beneath the wordmark when true. */
  showTagline?: boolean
  /** Stack logo above wordmark for centered auth and loading screens. */
  vertical?: boolean
  className?: string
}

const SIZE_CLASSES: Record<NonNullable<BrandMarkProps['size']>, { img: string; text: string }> = {
  xs: { img: 'h-7 w-7', text: 'text-base' },
  sm: { img: 'h-8 w-8', text: 'text-lg' },
  md: { img: 'h-10 w-10', text: 'text-xl' },
  lg: { img: 'h-14 w-14', text: 'text-2xl' },
  xl: { img: 'h-20 w-20', text: 'text-3xl' },
}

export const TRUSTSETU_TAGLINE = 'Building Trust. Connecting Citizens. Empowering Governance.'

/**
 * Official TrustSetu brand emblem + dual-tone wordmark ("Trust" in #064E1B, "Setu" in #FF9933).
 * Preserves the original uploaded PNG design, colors, aspect ratio (1:1), and transparency.
 */
export function BrandMark({
  size = 'md',
  subtitle,
  showTagline = false,
  vertical = false,
  className = '',
}: BrandMarkProps) {
  const dims = SIZE_CLASSES[size]

  return (
    <span
      className={`inline-flex ${
        vertical ? 'flex-col items-center text-center gap-2.5' : 'flex-row items-center gap-2.5'
      } min-w-0 ${className}`.trim()}
    >
      <img
        src="/trustsetu-logo.png"
        alt="TrustSetu official emblem"
        className={`${dims.img} aspect-square object-contain shrink-0 select-none bg-transparent`}
        decoding="async"
      />
      <span className="flex flex-col min-w-0 leading-none">
        <span
          className={`${dims.text} font-brand font-bold tracking-tight whitespace-nowrap`}
        >
          <span className="brand-word-trust">Trust</span>
          <span className="brand-word-setu">Setu</span>
        </span>
        {subtitle && (
          <span className="mt-1 text-[11px] font-medium tracking-wide text-text-secondary truncate">
            {subtitle}
          </span>
        )}
        {showTagline && (
          <span className="mt-1.5 text-xs font-medium text-text-secondary leading-snug">
            {TRUSTSETU_TAGLINE}
          </span>
        )}
      </span>
    </span>
  )
}
