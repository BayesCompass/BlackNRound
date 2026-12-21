import type { ReactNode } from "react"
import { Navigate } from "react-router"
import { useAuth } from "./AuthContext"

export function DemoAuthScreen({ children }: { children: ReactNode }) {
  const { demoMode, demoReady } = useAuth()
  if (!demoReady) {
    return null
  }
  if (demoMode) {
    return <Navigate to="/" replace />
  }
  return children
}
