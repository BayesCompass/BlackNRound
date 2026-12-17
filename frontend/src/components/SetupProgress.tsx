import { NavLink, useLocation } from "react-router"
import type { SetupSnapshot, StepStatus } from "../types/setup"

const statusLabel: Record<StepStatus, string> = {
  pending: "Not started",
  skipped: "Skipped",
  completed: "Complete",
}

export function SetupProgress({ snapshot }: { snapshot: SetupSnapshot }) {
  const { pathname } = useLocation()
  const { completed, total, skipped } = snapshot.progress
  const width = total === 0 ? 0 : Math.round((completed / total) * 100)
  const skippedNote = skipped === 1 ? "1 skipped" : skipped > 1 ? `${skipped} skipped` : ""

  return (
    <section aria-labelledby="setup-progress-label">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 id="setup-progress-label" className="text-sm font-semibold">
          Setup progress
        </h2>
        <p className="text-sm text-stone-600">
          {completed} of {total} complete
          {skippedNote ? ` · ${skippedNote}` : ""}
          {snapshot.status === "completed" ? " · Setup complete" : ""}
        </p>
      </div>
      <div
        className="mt-2 h-2 rounded-full bg-[#f4f5fa]"
        role="progressbar"
        aria-valuenow={completed}
        aria-valuemin={0}
        aria-valuemax={total}
        aria-label="Setup steps complete"
      >
        <div className="h-2 rounded-full bg-[#f26a1b]" style={{ width: `${width}%` }} />
      </div>
      <ol className="mt-3 flex gap-2 overflow-x-auto pb-1">
        {snapshot.steps.map((step) => {
          const active = pathname === step.path
          return (
            <li key={step.step_key} className="shrink-0">
              <NavLink
                to={step.path}
                className={`block rounded-md px-3 py-2 text-sm ${
                  active ? "bg-[#f26a1b] text-white" : "bg-[#f4f5fa] text-[#23253a] ring-1 ring-[#e6e8f1]"
                }`}
              >
                <span className="font-medium">
                  {step.position}. {step.title}
                </span>
                <span className={`mt-0.5 block text-xs ${active ? "text-white/70" : "text-stone-500"}`}>
                  {statusLabel[step.status]}
                </span>
              </NavLink>
            </li>
          )
        })}
      </ol>
    </section>
  )
}
