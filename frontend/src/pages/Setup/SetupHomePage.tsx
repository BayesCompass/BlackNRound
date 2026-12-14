import { Link, useOutletContext } from "react-router"
import type { StepStatus } from "../../types/setup"
import type { SetupController } from "./setupContext"
import { StepActions } from "./StepActions"

const statusLabel: Record<StepStatus, string> = {
  pending: "Not started",
  skipped: "Skipped",
  completed: "Complete",
}

export function SetupHomePage() {
  const { snapshot, refresh } = useOutletContext<SetupController>()

  return (
    <div className="space-y-4">
      {snapshot.steps.map((step) => (
        <article key={step.step_key} className="rounded-lg border border-black/10 bg-white px-5 py-4">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <h3 className="text-base font-semibold">
                {step.position}. {step.title}
              </h3>
              <p className="mt-1 max-w-2xl text-sm leading-6 text-stone-600">{step.description}</p>
            </div>
            <p className="text-xs font-medium uppercase tracking-wide text-stone-500">{statusLabel[step.status]}</p>
          </div>
          <Link to={step.path} className="mt-3 inline-block text-sm font-medium underline">
            Open step
          </Link>
          <StepActions
            stepKey={step.step_key}
            status={step.status}
            refresh={refresh}
            completeLabel="Mark complete"
          />
        </article>
      ))}
    </div>
  )
}
