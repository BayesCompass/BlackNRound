import { useCallback, useEffect, useState } from "react"
import { fetchHealth } from "../services/health"
import type { HealthReport } from "../types/health"

export type HealthState =
  | { phase: "loading" }
  | { phase: "unreachable" }
  | { phase: "loaded"; report: HealthReport }

export function useHealth() {
  const [attempt, setAttempt] = useState(0)
  const [state, setState] = useState<HealthState>({ phase: "loading" })

  const reload = useCallback(() => {
    setState({ phase: "loading" })
    setAttempt((value) => value + 1)
  }, [])

  useEffect(() => {
    const controller = new AbortController()
    fetchHealth(controller.signal)
      .then((report) => {
        if (!controller.signal.aborted) {
          setState({ phase: "loaded", report })
        }
      })
      .catch(() => {
        if (!controller.signal.aborted) {
          setState({ phase: "unreachable" })
        }
      })
    return () => controller.abort()
  }, [attempt])

  return { state, reload }
}
