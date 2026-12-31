/**
 * Authentication context — provides current user identity throughout the app.
 * Session is managed via HttpOnly cookie; this context only tracks UI state.
 */
import { createContext, useCallback, useContext, useEffect, useState, type ReactNode } from 'react'
import { authApi, type UserIdentity } from '@/lib/api'

interface AuthContextValue {
  user: UserIdentity | null
  isLoading: boolean
  login: (email: string, password: string) => Promise<UserIdentity>
  logout: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<UserIdentity | null>(null)
  const [isLoading, setIsLoading] = useState(true)

  // On mount, check if we have an active session
  useEffect(() => {
    authApi.me()
      .then((res) => setUser(res.data))
      .catch(() => setUser(null))
      .finally(() => setIsLoading(false))
  }, [])

  const login = useCallback(async (email: string, password: string): Promise<UserIdentity> => {
    const res = await authApi.login(email, password)
    setUser(res.data)
    return res.data
  }, [])

  const logout = useCallback(async () => {
    await authApi.logout()
    setUser(null)
  }, [])

  return (
    <AuthContext.Provider value={{ user, isLoading, login, logout }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider')
  return ctx
}
