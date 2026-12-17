import { Link } from "react-router"
import { useAuth } from "../auth/AuthContext"
import { firstAllowedPath } from "../auth/moduleAccess"
import { useDocumentTitle } from "../hooks/useDocumentTitle"

export function ForbiddenPage() {
  useDocumentTitle("Not allowed")
  const { user } = useAuth()
  const home = firstAllowedPath(user?.modules ?? [])
  return (
    <section className="card">
      <h2 className="m-0 text-[15px] font-semibold">You can&apos;t open this.</h2>
      <p className="note mt-2">This page is not available for your role.</p>
      <Link className="btn sm" to={home} style={{ marginTop: 12, display: "inline-flex" }}>
        Back
      </Link>
    </section>
  )
}
