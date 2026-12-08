import { useQuery, useQueryClient } from '@tanstack/react-query'
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from 'react'
import { setSessionExpiredHandler, tokens } from '../api/client'
import { getMe, login as apiLogin, register as apiRegister } from '../api/endpoints'
import type { RegisterRequest, User } from '../api/types'

interface AuthState {
  user: User | undefined
  /** True while we don't yet know whether the stored token is valid. */
  checking: boolean
  login: (email: string, password: string) => Promise<void>
  register: (data: RegisterRequest) => Promise<void>
  logout: () => void
}

const AuthContext = createContext<AuthState | null>(null)

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient()
  const [hasToken, setHasToken] = useState(() => Boolean(tokens.access))

  const me = useQuery({ queryKey: ['me'], queryFn: getMe, enabled: hasToken, retry: false })

  const logout = useCallback(() => {
    tokens.clear()
    setHasToken(false)
    queryClient.clear()
  }, [queryClient])

  useEffect(() => setSessionExpiredHandler(logout), [logout])

  const login = useCallback(
    async (email: string, password: string) => {
      tokens.save(await apiLogin(email, password))
      queryClient.clear()
      setHasToken(true)
      await queryClient.fetchQuery({ queryKey: ['me'], queryFn: getMe })
    },
    [queryClient],
  )

  const register = useCallback(
    async (data: RegisterRequest) => {
      await apiRegister(data)
      await login(data.email, data.password)
    },
    [login],
  )

  const value = useMemo<AuthState>(
    () => ({
      user: hasToken ? me.data : undefined,
      checking: hasToken && me.isPending,
      login,
      register,
      logout,
    }),
    [hasToken, me.data, me.isPending, login, register, logout],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

// eslint-disable-next-line react/only-export-components
export function useAuth(): AuthState {
  const ctx = useContext(AuthContext)
  if (!ctx) throw new Error('useAuth must be used inside <AuthProvider>')
  return ctx
}
