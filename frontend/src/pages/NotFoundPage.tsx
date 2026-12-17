import { Link } from "react-router"
import { useDocumentTitle } from "../hooks/useDocumentTitle"

export function NotFoundPage() {
  useDocumentTitle("Page not found")
  return (
    <div>
      <h2 className="text-2xl font-semibold">That page is not in this build</h2>
      <p className="mt-2 max-w-2xl text-sm leading-6 text-stone-600">
        This build includes Dashboard, CRM, Simulation, and Settings.
      </p>
      <Link to="/" className="mt-5 inline-block text-sm font-medium text-[#2563eb] underline">
        Back to the dashboard
      </Link>
    </div>
  )
}
