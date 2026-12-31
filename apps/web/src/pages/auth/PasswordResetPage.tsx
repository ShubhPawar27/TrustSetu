import { BrandMark, TRUSTSETU_TAGLINE } from '@/components/BrandMark'
import { ThemeToggle } from '@/components/ThemeToggle'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { authApi } from '@/lib/api'

export function PasswordResetPage() {
  const [mode, setMode] = useState<'request' | 'reset'>('request')
  const [email, setEmail] = useState('')
  const [token, setToken] = useState('')
  const [newPassword, setNewPassword] = useState('')
  const [showPassword, setShowPassword] = useState(false)
  const [loading, setLoading] = useState(false)
  const [message, setMessage] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  async function handleRequest(e: React.FormEvent) {
    e.preventDefault()
    setLoading(true)
    setError(null)
    setMessage(null)
    try {
      const res = await authApi.requestPasswordReset(email.trim())
      setMessage(res.data.message || 'If registered, a reset link was generated.')
    } catch (err: any) {
      setError(err?.response?.data?.error?.message || 'Failed to request reset.')
    } finally {
      setLoading(false)
    }
  }

  async function handleReset(e: React.FormEvent) {
    e.preventDefault()
    setLoading(true)
    setError(null)
    setMessage(null)
    try {
      const res = await authApi.resetPassword(token.trim(), newPassword)
      setMessage(res.data.message || 'Password has been reset successfully.')
    } catch (err: any) {
      setError(err?.response?.data?.error?.message || 'Failed to reset password.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="auth-layout bg-surface-page flex flex-col justify-center sm:px-6 lg:px-8">
      <div className="auth-tools"><ThemeToggle /></div>
      <div className="mx-auto w-full max-w-md text-center">
        <Link to="/" aria-label="TrustSetu public portal home" className="inline-flex justify-center">
          <BrandMark size="lg" vertical />
        </Link>
        <p className="mt-2 text-xs font-medium text-brand-primary">{TRUSTSETU_TAGLINE}</p>
        <h1 className="mt-3 text-center text-h3 font-brand font-semibold text-text-primary">
          {mode === 'request' ? 'Request Password Reset' : 'Enter Reset Token & New Password'}
        </h1>
      </div>

      <div className="mt-8 mx-auto w-full max-w-md">
        <div className="bg-surface-card py-8 px-4 shadow rounded-lg sm:px-10 border border-border-default">
          {message && (
            <div role="status" className="p-4 mb-6 bg-success/10 border border-success text-success rounded text-sm">
              {message}
            </div>
          )}

          {error && (
            <div role="alert" className="p-4 mb-6 bg-danger/10 border border-danger text-danger rounded text-sm">
              {error}
            </div>
          )}

          {mode === 'request' ? (
            <form onSubmit={handleRequest} className="space-y-6">
              <div>
                <label htmlFor="reset-email" className="block text-sm font-medium text-text-secondary mb-1">
                  Registered Email Address
                </label>
                <input
                  id="reset-email"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-sm text-text-primary focus:outline-brand-primary"
                  placeholder="name@organization.org"
                />
              </div>

              <button
                type="submit"
                disabled={loading}
                className="w-full py-2 px-4 bg-brand-primary text-white text-sm font-medium rounded hover:bg-brand-primary/90 disabled:opacity-50"
              >
                {loading ? 'Sending...' : 'Request Reset Link'}
              </button>

              <div className="text-center pt-2">
                <button
                  type="button"
                  disabled={loading}
                  onClick={() => setMode('reset')}
                  className="text-xs text-link hover:underline"
                >
                  Use a reset token
                </button>
              </div>
            </form>
          ) : (
            <form onSubmit={handleReset} className="space-y-6">
              <div>
                <label htmlFor="reset-token" className="block text-sm font-medium text-text-secondary mb-1">
                  Reset Token
                </label>
                <input
                  id="reset-token"
                  type="text"
                  required
                  value={token}
                  onChange={(e) => setToken(e.target.value)}
                  className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-sm text-text-primary focus:outline-brand-primary"
                  placeholder="Paste reset token here"
                />
              </div>

              <div>
                <label htmlFor="reset-password" className="block text-sm font-medium text-text-secondary mb-1">
                  New Password (min 10 characters)
                </label>
                <input
                  id="reset-password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="new-password"
                  required
                  minLength={10}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className="w-full px-3 py-2 bg-surface-card border border-border-default rounded text-sm text-text-primary focus:outline-brand-primary"
                  placeholder="••••••••••"
                />
                <button type="button" className="text-xs text-brand-primary" aria-pressed={showPassword} onClick={() => setShowPassword(!showPassword)}>
                  {showPassword ? 'Hide password' : 'Show password'}
                </button>
              </div>

              <button
                type="submit"
                disabled={loading}
                className="w-full py-2 px-4 bg-brand-primary text-white text-sm font-medium rounded hover:bg-brand-primary/90 disabled:opacity-50"
              >
                {loading ? 'Resetting...' : 'Reset Password'}
              </button>

              <div className="text-center pt-2">
                <button
                  type="button"
                  disabled={loading}
                  onClick={() => setMode('request')}
                  className="text-xs text-link hover:underline"
                >
                  Back to request form
                </button>
              </div>
            </form>
          )}

          <div className="mt-6 border-t border-border-default pt-4 text-center">
            <Link to="/login" className="text-xs text-text-secondary hover:text-text-primary">
              Return to Sign In
            </Link>
          </div>
        </div>
      </div>
    </div>
  )
}
