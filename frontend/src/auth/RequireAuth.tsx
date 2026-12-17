import { Navigate, Outlet, useLocation } from "react-router"
import { useAuth } from "./AuthContext"
import { canOpenPath, firstAllowedPath } from "./moduleAccess"
import { ForbiddenPage } from "../pages/ForbiddenPage"

export function RequireAuth() {
  const { state, user } = useAuth()
  const location = useLocation()

  if (state.status === "loading") {
    return <section className="card">Checking sign-in…</section>
  }
  if (state.status === "error") {
    return (
      <section className="card">
        <h3>Sign-in status</h3>
        <p className="note">{state.message}</p>
      </section>
    )
  }
  if (state.status !== "ready" || !user) {
    return <Navigate to="/login" replace state={{ from: location.pathname }} />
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
