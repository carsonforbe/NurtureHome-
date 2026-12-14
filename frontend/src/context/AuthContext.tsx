import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import {
  api,
  setAccessToken,
  type ActivateResult,
  type LoginResult,
  type User,
} from '../lib/api'

type Status = 'loading' | 'authenticated' | 'anonymous'

interface AuthContextValue {
  user: User | null
  status: Status
  login: (email: string, password: string) => Promise<LoginResult>
  register: (body: {
    email: string
    full_name: string
    phone: string
    password: string
    accepted_terms: boolean
  }) => Promise<LoginResult>
  completeMfa: (mfaToken: string, code: string) => Promise<void>
  activateMfa: (mfaToken: string, code: string) => Promise<ActivateResult>
  refreshUser: () => Promise<void>
  clearSession: () => void
  logout: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

// Deduplicate the bootstrap refresh so React StrictMode's double effect does not
// rotate the refresh token twice and invalidate the browser session.
let bootstrapRequest: Promise<{ access: string; user: User }> | null = null
function bootstrapSession() {
  if (!bootstrapRequest) {
    bootstrapRequest = api.refresh().catch((error) => {
      bootstrapRequest = null
      throw error
    })
  }
  return bootstrapRequest
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null)
  const [status, setStatus] = useState<Status>('loading')

  const applySession = useCallback((payload: { access?: string; user?: User }) => {
    if (!payload.access || !payload.user) {
      throw new Error('The server did not return a complete session.')
    }
    setAccessToken(payload.access)
    setUser(payload.user)
    setStatus('authenticated')
  }, [])

  useEffect(() => {
    let cancelled = false
    bootstrapSession()
      .then((payload) => {
        if (cancelled) return
        setAccessToken(payload.access)
        setUser(payload.user)
        setStatus('authenticated')
      })
      .catch(() => {
        if (cancelled) return
        setAccessToken(null)
        setUser(null)
        setStatus('anonymous')
      })
    return () => {
      cancelled = true
    }
  }, [])

  const login = useCallback(async (email: string, password: string) => {
    const result = await api.login(email, password)
    if (result.access) applySession(result)
    return result
  }, [applySession])

  const register = useCallback(
    async (body: {
      email: string
      full_name: string
      phone: string
      password: string
      accepted_terms: boolean
    }) => {
      const result = await api.register(body)
      if (result.access) applySession(result)
      return result
    },
    [applySession],
  )

  const completeMfa = useCallback(
    async (mfaToken: string, code: string) => {
      const result = await api.verifyMfa(mfaToken, code)
      applySession(result)
    },
    [applySession],
  )

  const activateMfa = useCallback(
    async (mfaToken: string, code: string) => {
      const result = await api.activateMfa(mfaToken, code)
      if (result.access && result.user) applySession(result)
      return result
    },
    [applySession],
  )

  const refreshUser = useCallback(async () => {
    const fresh = await api.me()
    setUser(fresh)
  }, [])

  const clearSession = useCallback(() => {
    setAccessToken(null)
    setUser(null)
    setStatus('anonymous')
  }, [])

  const logout = useCallback(async () => {
    try {
      await api.logout()
    } finally {
      clearSession()
    }
  }, [clearSession])

  const value = useMemo(
    () => ({
      user,
      status,
      login,
      register,
      completeMfa,
      activateMfa,
      refreshUser,
      clearSession,
      logout,
    }),
    [user, status, login, register, completeMfa, activateMfa, refreshUser, clearSession, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error('useAuth must be used inside AuthProvider')
  return context
}
