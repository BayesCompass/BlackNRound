import type { SetupSnapshot } from "../../types/setup"

export type SetupController = {
  snapshot: SetupSnapshot
  refresh: () => Promise<void>
}
