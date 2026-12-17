import { useEffect, useState, type FormEvent } from "react"
import { Navigate, useNavigate } from "react-router"
import { useAuth } from "../../auth/AuthContext"
import { firstAllowedPath } from "../../auth/moduleAccess"
import { useDocumentTitle } from "../../hooks/useDocumentTitle"
import { bootstrapOwner, fetchBootstrapStatus } from "../../services/auth"
import { errorMessage } from "../../utils/errors"
import { loginDigits, validLoginMobile } from "../Settings/reference"

type Mode = "loading" | "sign-in" | "register"

export function LoginPage() {
  useDocumentTitle("Sign in")
  const { state, login, user } = useAuth()
  const navigate = useNavigate()
  const [mode, setMode] = useState<Mode>("loading")
  const [name, setName] = useState("")
  const [mobile, setMobile] = useState("")
  const [password, setPassword] = useState("")
  const [problem, setProblem] = useState<string | null>(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    const controller = new AbortController()
    fetchBootstrapStatus()
      .then((status) => {
        if (!controller.signal.aborted) {
          setMode(status.available ? "register" : "sign-in")
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setMode("sign-in")
        }
      })
    return () => controller.abort()
  }, [])

  if (state.status === "ready" && user) {
    if (user.must_change_password) {
      return <Navigate to="/change-password" replace />
    }
    return <Navigate to={firstAllowedPath(user.modules)} replace />
  }

  async function onSubmit(event: FormEvent) {
    event.preventDefault()
    const digits = loginDigits(mobile)
    if (!validLoginMobile(digits)) {
      setProblem("Enter a 10-digit mobile number starting with 6, 7, 8 or 9.")
      return
    }
    if (mode === "register" && name.trim().length < 1) {
      setProblem("Enter the person's name.")
      return
    }
    if (password.length < 12) {
      setProblem("Use at least 12 characters.")
      return
    }
    setBusy(true)
    setProblem(null)
    try {
      if (mode === "register") {
        await bootstrapOwner({ name: name.trim(), mobile: digits, password })
        const signedIn = await login(digits, password)
        navigate(signedIn.must_change_password ? "/change-password" : firstAllowedPath(signedIn.modules), { replace: true })
      } else {
        const signedIn = await login(digits, password)
        navigate(signedIn.must_change_password ? "/change-password" : firstAllowedPath(signedIn.modules), { replace: true })
      }
    } catch (error: unknown) {
      setProblem(errorMessage(error, mode === "register" ? "The owner account was not created." : "The mobile number or password is not right."))
      if (mode === "register") {
        try {
          const status = await fetchBootstrapStatus()
          if (!status.available) {
            setMode("sign-in")
          }
        } catch {
          // Keep the current mode.
        }
      }
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="auth-screen">
      <section className="card auth-card">
        <div className="brandmark auth-brand">
          <img className="logo" src="/brand-logo.jpg" alt="Black'N'Round" />
          <div className="tag2">Reimagining Tyre Retailing</div>
        </div>
        <h1>{mode === "register" ? "Create owner account" : "Sign in"}</h1>
        <p className="note">
          {mode === "register"
            ? "This workshop has no owner yet. Create the first owner with a mobile number and password."
            : "Use the mobile number and password for this workshop."}
        </p>
        {mode === "loading" ? <p className="note">Checking registration…</p> : null}
        {mode !== "loading" ? (
          <form className="form" style={{ marginTop: 12 }} onSubmit={(event) => void onSubmit(event)}>
            {mode === "register" ? (
              <label className="f">
                Name
                <input value={name} autoComplete="name" onChange={(event) => setName(event.target.value)} />
              </label>
            ) : null}
            <label className="f">
              Mobile
              <input value={mobile} inputMode="tel" autoComplete="username" onChange={(event) => setMobile(event.target.value)} />
            </label>
            <label className="f">
              Password
              <input
                type="password"
                value={password}
                autoComplete={mode === "register" ? "new-password" : "current-password"}
                onChange={(event) => setPassword(event.target.value)}
              />
            </label>
            {mode === "register" ? <p className="note">Password must be at least 12 characters.</p> : null}
            {problem ? <p className="note dn">{problem}</p> : null}
            <div className="row" style={{ marginTop: 16, gap: 10 }}>
              <button className="btn pri" type="submit" disabled={busy}>
                {busy ? "Please wait…" : mode === "register" ? "Create owner account" : "Sign in"}
              </button>
              {mode === "sign-in" ? null : (
                <button
                  className="btn ghost"
                  type="button"
                  disabled={busy}
                  onClick={() => {
                    setMode("sign-in")
                    setProblem(null)
                  }}
                >
                  I already have an account
                </button>
              )}
            </div>
          </form>
        ) : null}
      </section>
    </div>
  )
}
