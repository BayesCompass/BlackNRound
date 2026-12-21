import { Navigate, Outlet, useLocation } from "react-router"
import { useAuth } from "./AuthContext"
import { canOpenPath, firstAllowedPath } from "./moduleAccess"
import { ForbiddenPage } from "../pages/ForbiddenPage"

export function RequireAuth() {
  const { state, user, demoMode } = useAuth()
  const location = useLocation()

  if (demoMode || state.status !== "ready" || !user) {
    return <Outlet />
  }
  if (user.must_change_password && location.pathname !== "/change-password") {
    return <Navigate to="/change-password" replace />
  }
  if (!user.must_change_password && !canOpenPath(user.modules, location.pathname, user.role)) {
    if (location.pathname === "/") {
      return <Navigate to={firstAllowedPath(user.modules)} replace />
    }
    return <ForbiddenPage />
  }
  return <Outlet />
}
