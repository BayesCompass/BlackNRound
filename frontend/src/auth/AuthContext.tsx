import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react"
import axios from "axios"
import { api } from "../services/api"
import { changePassword as changePasswordRequest, fetchSession, signIn, signOut } from "../services/auth"
import { fetchDemoMode } from "../services/demo"
import type { SessionUser } from "../types/auth"
import { errorMessage } from "../utils/errors"

type AuthState =
  | { status: "loading" }
  | { status: "signed-out" }
  | { status: "ready"; user: SessionUser }
  | { status: "error"; message: string }

type AuthContextValue = {
  state: AuthState
  user: SessionUser | null
  refresh: () => Promise<SessionUser | null>
  login: (mobile: string, password: string) => Promise<SessionUser>
  logout: () => Promise<void>
  changePassword: (currentPassword: string, newPassword: string) => Promise<void>
  clearSession: () => void
  demoMode: boolean
  demoReady: boolean
}

const AuthContext = createContext<AuthContextValue | null>(null)

function isUnauthorized(error: unknown): boolean {
  if (axios.isAxiosError(error)) {
    return error.response?.status === 401
  }
  if (typeof error === "object" && error !== null && "response" in error) {
    const status = (error as { response?: { status?: number } }).response?.status
    return status === 401
  }
  return false
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AuthState>({ status: "loading" })
  const [demoMode, setDemoMode] = useState(false)
  const [demoReady, setDemoReady] = useState(false)

  const refresh = useCallback(async () => {
    try {
      const user = await fetchSession()
      setState({ status: "ready", user })
      return user
    } catch (error: unknown) {
      if (isUnauthorized(error)) {
        setState({ status: "signed-out" })
        return null
      }
      setState({ status: "error", message: errorMessage(error, "Sign-in status could not be loaded.") })
      return null
    }
  }, [])

  useEffect(() => {
    void refresh()
  }, [refresh])

  useEffect(() => {
    let cancelled = false
    fetchDemoMode()
      .then((enabled) => {
        if (!cancelled) {
          setDemoMode(enabled)
          setDemoReady(true)
        }
      })
      .catch(() => {
        if (!cancelled) {
          setDemoMode(false)
          setDemoReady(true)
        }
      })
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    const id = api.interceptors.response.use(
      (response) => response,
      (error: unknown) => {
        if (axios.isAxiosError(error) && error.response?.status === 401) {
          const url = String(error.config?.url ?? "")
          if (!url.includes("/auth/login") && !url.includes("/auth/bootstrap") && !url.includes("/auth/bootstrap-status")) {
            setState({ status: "signed-out" })
          }
        }
        return Promise.reject(error)
      },
    )
    return () => api.interceptors.response.eject(id)
  }, [])

  const login = useCallback(async (mobile: string, password: string) => {
    await signIn(mobile, password)
    const user = await fetchSession()
    setState({ status: "ready", user })
    return user
  }, [])

  const logout = useCallback(async () => {
    try {
      await signOut()
    } catch {
      // Cookie may already be gone.
    }
    setState({ status: "signed-out" })
  }, [])

  const changePassword = useCallback(async (currentPassword: string, newPassword: string) => {
    await changePasswordRequest(currentPassword, newPassword)
    const user = await fetchSession()
    setState({ status: "ready", user })
  }, [])

  const clearSession = useCallback(() => {
    setState({ status: "signed-out" })
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({
      state,
      user: state.status === "ready" ? state.user : null,
      refresh,
      login,
      logout,
      changePassword,
      clearSession,
      demoMode,
      demoReady,
    }),
    [state, refresh, login, logout, changePassword, clearSession, demoMode, demoReady],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext)
  if (!value) {
    throw new Error("useAuth must be used inside AuthProvider.")
  }
  return value
}
