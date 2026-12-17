import { useState } from "react"
import type { StepStatus } from "../../types/setup"
import { errorMessage } from "../../utils/errors"
import { completeStep, resumeStep, skipStep } from "../../services/setup"

export function StepActions({
  stepKey,
  status,
  refresh,
  beforeAction,
  completeLabel,
}: {
  stepKey: string
  status: StepStatus
  refresh: () => Promise<void>
  beforeAction?: () => Promise<void>
  completeLabel: string
}) {
  const [pending, setPending] = useState<"skip" | "resume" | "complete" | null>(null)
  const [message, setMessage] = useState<string | null>(null)
  const [tone, setTone] = useState<"good" | "bad">("good")

  async function run(kind: "skip" | "resume" | "complete", action: () => Promise<unknown>, success: string) {
    setPending(kind)
    setMessage(null)
    try {
      if (beforeAction) {
        await beforeAction()
      }
      await action()
      await refresh()
      setTone("good")
      setMessage(success)
    } catch (error: unknown) {
      setTone("bad")
      setMessage(errorMessage(error, "That setup action failed."))
    } finally {
      setPending(null)
    }
  }

  return (
    <div className="mt-4">
      <div className="flex flex-wrap gap-2">
        {status !== "completed" ? (
          <button
            type="button"
            disabled={pending !== null}
            onClick={() =>
              void run("skip", () => skipStep(stepKey), "Step skipped. You can resume it from the progress list.")
            }
            className="rounded-md border border-[#e6e8f1] bg-white px-3 py-2 text-sm font-medium text-[#23253a] hover:border-[#f26a1b] hover:text-[#f26a1b] disabled:opacity-60"
          >
            {pending === "skip" ? "Skipping…" : "Skip for now"}
          </button>
        ) : null}
        {status !== "pending" ? (
          <button
            type="button"
            disabled={pending !== null}
            onClick={() => void run("resume", () => resumeStep(stepKey), "Step reopened.")}
            className="rounded-md border border-[#e6e8f1] bg-white px-3 py-2 text-sm font-medium text-[#23253a] hover:border-[#f26a1b] hover:text-[#f26a1b] disabled:opacity-60"
          >
            {pending === "resume" ? "Reopening…" : "Resume"}
          </button>
        ) : null}
        <button
          type="button"
          disabled={pending !== null}
          onClick={() => void run("complete", () => completeStep(stepKey), "Step marked complete.")}
          className="rounded-md bg-[#f26a1b] px-3 py-2 text-sm font-medium text-white disabled:opacity-60"
        >
          {pending === "complete" ? "Saving…" : completeLabel}
        </button>
      </div>
      {message ? (
        <p className={`mt-3 text-sm ${tone === "good" ? "text-emerald-800" : "text-red-800"}`} role="status">
          {message}
        </p>
      ) : null}
    </div>
  )
}
