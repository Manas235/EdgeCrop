import { createContext, useCallback, useContext, useMemo } from 'react'
import {
  fetchCurrentUser,
  registerAccount,
  saveAccessToken,
} from '../../services/api.js'

const AuthContext = createContext(null)

export function AuthProvider({ children }) {
  const signUp = useCallback(async (credentials) => {
    const result = await registerAccount(credentials)
    saveAccessToken(result.access_token)
    return fetchCurrentUser()
  }, [])

  const value = useMemo(() => ({ signUp }), [signUp])

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) {
    throw new Error('useAuth must be used within AuthProvider.')
  }
  return context
}
