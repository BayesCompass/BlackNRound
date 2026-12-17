import { useState, type FormEvent } from "react"
import { Navigate, useNavigate } from "react-router"
import { useAuth } from "../../auth/AuthContext"
import { firstAllowedPath } from "../../auth/moduleAccess"
import { useDocumentTitle } from "../../hooks/useDocumentTitle"
import { errorMessage } from "../../utils/errors"

export function ChangePasswordPage() {
  useDocumentTitle("Choose password")
  const { state, user, changePassword, logout, refresh } = useAuth()
  const navigate = useNavigate()
  const [current, setCurrent] = useState("")
  const [next, setNext] = useState("")
  const [problem, setProblem] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  if (state.status === "loading") {
    return <section className="card">Checking sign-in…</section>
  }
  if (state.status !== "ready" || !user) {
    return <Navigate to="/login" replace />
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    if (next.length < 12) {
      setProblem("Use at least 12 characters.")
      return
    }
    setBusy(true)
    setProblem(null)
    try {
      await changePassword(current, next)
      const refreshed = await refresh()
      navigate(firstAllowedPath(refreshed?.modules ?? []), { replace: true })
    } catch (error: unknown) {
      setProblem(errorMessage(error, "The password was not changed."))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="auth-screen">
      <section className="card auth-card">
        <h1>Choose your password</h1>
        <p className="note">
          {user.must_change_password
            ? "The temporary password has to be replaced before any module opens."
            : "Enter your current password, then a new one of at least 12 characters."}
        </p>
        <form className="form" style={{ marginTop: 12 }} onSubmit={(event) => void onSubmit(event)}>
          <label className="f">
            Current password
            <input type="password" value={current} autoComplete="current-password" onChange={(event) => setCurrent(event.target.value)} />
          </label>
          <label className="f">
            New password
            <input type="password" value={next} autoComplete="new-password" onChange={(event) => setNext(event.target.value)} />
          </label>
          {problem ? <p className="note dn">{problem}</p> : null}
          <div className="row" style={{ marginTop: 16, gap: 10 }}>
            <button className="btn pri" type="submit" disabled={busy}>
              {busy ? "Saving…" : "Save password"}
            </button>
            <button className="btn ghost" type="button" disabled={busy} onClick={() => void logout().then(() => navigate("/login", { replace: true }))}>
              Sign out
            </button>
          </div>
        </form>
      </section>
    </div>
  )
}
