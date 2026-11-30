import { createContext, useCallback, useContext, useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { ApiError, get, post } from './api'
import type { Role, User } from './types'

interface AuthState {
  user: User | null
  loading: boolean
  login: (email: string, password: string, role: Role, remember: boolean) => Promise<User>
  logout: () => Promise<void>
  refresh: () => Promise<void>
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [loading, setLoading] = useState(true)

  const refresh = useCallback(async () => {
    try {
      setUser(await get<User>('/auth/me/'))
    } catch (e) {
      if (e instanceof ApiError && (e.status === 401 || e.status === 403)) setUser(null)
    }
  }, [])

  useEffect(() => {
    // 1) obtain the CSRF cookie, 2) ask who we are (session cookie is HttpOnly).
    get('/auth/csrf/')
      .catch(() => undefined)
      .then(refresh)
      .finally(() => setLoading(false))
  }, [refresh])

  const login = async (email: string, password: string, role: Role, remember: boolean) => {
    const u = await post<User>('/auth/login/', { email, password, role, remember })
    setUser(u)
    return u
  }

  const logout = async () => {
    try { await post('/auth/logout/') } finally {
      setUser(null)
      await get('/auth/csrf/').catch(() => undefined)
    }
  }

  return (
    <AuthContext.Provider value={{ user, loading, login, logout, refresh }}>
      {children}
    </AuthContext.Provider>
  )
}

export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth outside provider')
  return ctx
}

export function homeFor(role: Role): string {
  return role === 'admin' ? '/admin' : role === 'club' ? '/club' : '/student'
}
