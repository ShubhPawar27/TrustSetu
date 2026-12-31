import { cleanup, render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router-dom'
import { QueryClient, QueryClientProvider } from '@tanstack/react-query'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { BrandMark, TRUSTSETU_TAGLINE } from '@/components/BrandMark'
import { LoadingPage } from '@/components/LoadingPage'
import { PublicShell } from '@/app/shells/PublicShell'
import { LoginPage } from '@/pages/auth/LoginPage'

vi.mock('@/features/auth/AuthContext', () => ({
  useAuth: () => ({
    user: null,
    isLoading: false,
    login: vi.fn(),
    logout: vi.fn(),
  }),
}))

describe('TrustSetu Official Branding & Logo Integration', () => {
  beforeEach(() => {
    cleanup()
  })

  it('BrandMark renders uploaded PNG logo, dual-tone wordmark, and tagline', () => {
    render(<BrandMark size="md" showTagline />)
    const img = screen.getByAltText('TrustSetu official emblem') as HTMLImageElement
    expect(img.getAttribute('src')).toBe('/trustsetu-logo.png')
    expect(screen.getByText('Trust')).toHaveClass('brand-word-trust')
    expect(screen.getByText('Setu')).toHaveClass('brand-word-setu')
    expect(screen.getByText(TRUSTSETU_TAGLINE)).toBeInTheDocument()
  })

  it('LoadingPage renders official TrustSetu logo and tagline', () => {
    render(<LoadingPage />)
    expect(screen.getByAltText('TrustSetu official emblem').getAttribute('src')).toBe('/trustsetu-logo.png')
    expect(screen.getByText(TRUSTSETU_TAGLINE)).toBeInTheDocument()
  })

  it('PublicShell header and footer render TrustSetu branding without TrustSetu360', () => {
    const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } })
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter initialEntries={['/']}>
          <PublicShell />
        </MemoryRouter>
      </QueryClientProvider>
    )
    expect(screen.getAllByAltText('TrustSetu official emblem').length).toBeGreaterThanOrEqual(2)
    expect(screen.getByText(TRUSTSETU_TAGLINE)).toBeInTheDocument()
    expect(screen.queryByText(/TrustSetu360/i)).toBeNull()
  })

  it('LoginPage renders TrustSetu logo, heading, and tagline', () => {
    render(
      <MemoryRouter>
        <LoginPage />
      </MemoryRouter>
    )
    expect(screen.getByRole('heading', { name: 'Sign in to TrustSetu' })).toBeInTheDocument()
    expect(screen.getByAltText('TrustSetu official emblem').getAttribute('src')).toBe('/trustsetu-logo.png')
    expect(screen.getByText(TRUSTSETU_TAGLINE)).toBeInTheDocument()
  })
})
