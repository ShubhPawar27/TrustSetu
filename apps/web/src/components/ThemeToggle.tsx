import { useSyncExternalStore } from 'react'

function subscribe(update: () => void) {
  window.addEventListener('trustsetu-theme-change', update)
  return () => window.removeEventListener('trustsetu-theme-change', update)
}

export function ThemeToggle() {
  const dark = useSyncExternalStore(
    subscribe,
    () => document.documentElement.dataset.theme === 'dark'
  )
  function toggle() {
    const next = dark ? 'light' : 'dark'
    document.documentElement.dataset.theme = next
    try {
      localStorage.setItem('trustsetu-theme', next)
    } catch {
      /* Theme still applies to this tab. */
    }
    window.dispatchEvent(new Event('trustsetu-theme-change'))
  }
  return (
    <button
      type="button"
      className="theme-toggle"
      aria-label="Dark theme"
      aria-pressed={dark}
      onClick={toggle}
    >
      <svg
        width="18"
        height="18"
        viewBox="0 0 24 24"
        fill="none"
        stroke="currentColor"
        strokeWidth="1.7"
        aria-hidden="true"
      >
        {dark ? (
          <>
            <circle cx="12" cy="12" r="4" />
            <path d="M12 1v3m0 16v3M1 12h3m16 0h3M4 4l2 2m12 12 2 2M4 20l2-2M18 6l2-2" />
          </>
        ) : (
          <path d="M20.8 14.1A9 9 0 0 1 9.9 3.2a9 9 0 1 0 10.9 10.9Z" />
        )}
      </svg>
      <span>Dark theme</span>
    </button>
  )
}
