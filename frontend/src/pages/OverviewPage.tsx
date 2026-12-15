import { StatusRow } from "../components/StatusRow"
import { useDocumentTitle } from "../hooks/useDocumentTitle"
import { useHealth } from "../hooks/useHealth"

export function OverviewPage() {
  useDocumentTitle("Overview")
  const { state, reload } = useHealth()

  const apiTone = state.phase === "loading" ? "neutral" : state.phase === "unreachable" ? "bad" : "good"
  const apiValue =
    state.phase === "loading"
      ? "Checking"
      : state.phase === "unreachable"
        ? "Unreachable"
        : "Reachable"

  const databaseTone =
    state.phase !== "loaded" ? "neutral" : state.report.database === "ok" ? "good" : "bad"
  const databaseValue =
    state.phase === "loading"
      ? "Checking"
      : state.phase === "unreachable"
        ? "Unknown"
        : state.report.database === "ok"
          ? "Connected"
          : "Unavailable"

  return (
    <div>
      <p className="text-xs uppercase tracking-[0.16em] text-stone-500">Foundation</p>
      <h2 className="mt-1 text-2xl font-semibold">Black'N'Round</h2>
      <p className="mt-2 max-w-2xl text-sm leading-6 text-stone-600">
        This screen confirms that the browser, the API, and PostgreSQL can reach each other.
        Dealer setup stores the monthly expense template. CRM, month-by-month Simulation,
        and buy-ahead Simulation are loaded. Copying a buy-ahead order does not create a purchase.
      </p>

      <section className="mt-6 rounded-lg border border-black/10 bg-white px-5 py-2" aria-live="polite">
        <h3 className="pt-3 text-sm font-semibold">Connection</h3>
        <dl className="mt-1">
          <StatusRow label="API" value={apiValue} tone={apiTone} />
          <StatusRow label="Database" value={databaseValue} tone={databaseTone} />
        </dl>
      </section>

      {state.phase === "unreachable" ? (
        <p className="mt-4 text-sm text-red-800" role="alert">
          The API did not respond. Start the backend, then check again.
        </p>
      ) : null}
      {state.phase === "loaded" && state.report.database !== "ok" ? (
        <p className="mt-4 text-sm text-red-800" role="alert">
          The API is up and PostgreSQL is not. Check DATABASE_URL and that the database is running.
        </p>
      ) : null}

      <button
        type="button"
        onClick={reload}
        className="mt-5 rounded-md border border-black/15 bg-white px-3 py-2 text-sm font-medium hover:bg-stone-50"
      >
        Check again
      </button>
    </div>
  )
}
