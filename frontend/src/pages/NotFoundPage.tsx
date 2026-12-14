import { Link } from "react-router"
import { useDocumentTitle } from "../hooks/useDocumentTitle"

export function NotFoundPage() {
  useDocumentTitle("Page not found")
  return (
    <div>
      <h2 className="text-2xl font-semibold">That page is not in this build</h2>
      <p className="mt-2 max-w-2xl text-sm leading-6 text-stone-600">
        The foundation only includes Overview, CRM, and Simulation. Feature screens come later.
      </p>
      <Link to="/" className="mt-5 inline-block text-sm font-medium underline">
        Back to overview
      </Link>
    </div>
  )
}
