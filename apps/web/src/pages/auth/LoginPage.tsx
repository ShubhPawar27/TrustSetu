import { BrandMark, TRUSTSETU_TAGLINE } from '@/components/BrandMark'
import { ThemeToggle } from '@/components/ThemeToggle'
import { useState, type FormEvent } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '@/features/auth/AuthContext'
import {
  hasAnyNgoRole,
  isPlatformAdmin,
  isPublicationModerator,
  isReviewer,
} from '@/lib/permissions'

export function LoginPage() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [isLoading, setIsLoading] = useState(false)

  async function handleSubmit(e: FormEvent) {
    e.preventDefault()
    setError(null)
    setIsLoading(true)
    try {
      const user = await login(email, password)
      if (hasAnyNgoRole(user)) {
        navigate(`/dashboard/${user.organization_memberships[0].organization_id}`)
      } else if (isPlatformAdmin(user)) {
        navigate('/admin')
      } else if (isPublicationModerator(user)) {
        navigate('/moderation/disclosures')
      } else if (isReviewer(user)) {
        navigate('/review/dashboard')
      } else {
        navigate('/')
      }
    } catch (err: unknown) {
      const msg = (err as { response?: { data?: { error?: { message?: string } } } })
        ?.response?.data?.error?.message
      setError(msg ?? 'Sign in failed. Please check your details and try again.')
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <div className="auth-layout flex items-center justify-center bg-surface-page">
      <div className="auth-tools"><ThemeToggle /></div>
      <div className="w-full max-w-sm">
        <div className="text-left mb-6">
          <Link to="/" aria-label="TrustSetu public portal home" className="inline-flex mb-4">
            <BrandMark size="lg" />
          </Link>
          <h1 className="text-h2 font-brand font-bold text-text-primary">Sign in to TrustSetu</h1>
          <p className="mt-1 text-xs font-medium text-brand-primary">{TRUSTSETU_TAGLINE}</p>
          <p className="mt-1.5 text-sm text-text-muted">Access your organization or assigned workspace.</p>
        </div>
        <div className="bg-surface-card rounded-lg shadow-sm border border-border-default p-5 sm:p-8">
          <form onSubmit={handleSubmit} className="space-y-5" aria-label="Sign in form">
            {error && (
              <div role="alert" className="rounded bg-red-50 border border-danger/20 p-3 text-sm text-danger">
                {error}
              </div>
            )}
            <div>
              <label htmlFor="email" className="block text-sm font-medium text-text-primary mb-1">
                Email address <span aria-hidden="true" className="text-danger">*</span>
              </label>
              <input
                id="email"
                type="email"
                autoComplete="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="block w-full rounded border border-border-default px-3 py-2 text-sm text-text-primary focus:border-brand-primary focus:outline-none focus:ring-1 focus:ring-brand-primary"
              />
            </div>
            <div>
              <div className="flex items-center justify-between mb-1">
                <label htmlFor="password" className="block text-sm font-medium text-text-primary">
                  Password <span aria-hidden="true" className="text-danger">*</span>
                </label>
                <Link to="/reset-password" className="text-xs text-brand-primary hover:underline">
                  Forgot password?
                </Link>
              </div>
              <input
                id="password"
                type={showPassword ? 'text' : 'password'}
                autoComplete="current-password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="block w-full rounded border border-border-default px-3 py-2 text-sm text-text-primary focus:border-brand-primary focus:outline-none focus:ring-1 focus:ring-brand-primary"
              />
              <button type="button" className="text-xs text-brand-primary" aria-pressed={showPassword} onClick={() => setShowPassword(!showPassword)}>
                {showPassword ? 'Hide password' : 'Show password'}
              </button>
            </div>
            <button
              type="submit"
              disabled={isLoading}
              className="w-full min-h-[40px] bg-brand-primary hover:bg-brand-hover text-white font-medium text-sm py-2 px-4 rounded transition-colors disabled:opacity-60 disabled:cursor-not-allowed"
            >
              {isLoading ? 'Signing in…' : 'Sign in'}
            </button>
          </form>
        </div>
        <p className="mt-4 text-center text-xs text-text-muted">
          NGO onboarding &amp; account registration is managed by the platform administrator.
          {' '}<Link className="text-action" to="/">Return to public portal</Link>
        </p>
      </div>
    </div>
  )
}
