import { useCallback, useEffect, useState } from "react"
import { Outlet } from "react-router"
import { SetupProgress } from "../../components/SetupProgress"
import { useDocumentTitle } from "../../hooks/useDocumentTitle"
import { fetchSetup } from "../../services/setup"
import type { SetupSnapshot } from "../../types/setup"
import { errorMessage } from "../../utils/errors"

type Phase =
  | { kind: "loading" }
  | { kind: "error"; message: string }
  | { kind: "ready"; snapshot: SetupSnapshot }

export function SetupLayout() {
  useDocumentTitle("Setup")
  const [phase, setPhase] = useState<Phase>({ kind: "loading" })

  useEffect(() => {
    const controller = new AbortController()
    fetchSetup(controller.signal)
      .then((snapshot) => {
        if (!controller.signal.aborted) {
          setPhase({ kind: "ready", snapshot })
        }
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) {
          setPhase({ kind: "error", message: errorMessage(error, "Setup could not be loaded.") })
        }
      })
    return () => controller.abort()
  }, [])

  const refresh = useCallback(async () => {
    const snapshot = await fetchSetup()
    setPhase({ kind: "ready", snapshot })
  }, [])

  const retry = useCallback(async () => {
    setPhase({ kind: "loading" })
    try {
      const snapshot = await fetchSetup()
      setPhase({ kind: "ready", snapshot })
    } catch (error: unknown) {
      setPhase({ kind: "error", message: errorMessage(error, "Setup could not be loaded.") })
    }
  }, [])

  if (phase.kind === "loading") {
    return <p className="text-sm text-stone-600">Loading dealer setup…</p>
  }

  if (phase.kind === "error") {
    return (
      <div>
        <p className="text-sm text-red-800" role="alert">
          {phase.message}
        </p>
        <button
          type="button"
          onClick={() => void retry()}
          className="mt-4 rounded-md border border-black/15 bg-white px-3 py-2 text-sm font-medium"
        >
          Try again
        </button>
      </div>
    )
  }

  return (
    <div>
      <p className="text-xs uppercase tracking-[0.16em] text-stone-500">Dealer setup</p>
      <h2 className="mt-1 text-2xl font-semibold">Onboarding</h2>
      <p className="mt-2 max-w-2xl text-sm leading-6 text-stone-600">
        Work through the steps in any order. A skipped step stays on this list until you resume it.
      </p>
      <div className="mt-6">
        <SetupProgress snapshot={phase.snapshot} />
      </div>
      <div className="mt-6">
        <Outlet context={{ snapshot: phase.snapshot, refresh }} />
      </div>
    </div>
  )
}
