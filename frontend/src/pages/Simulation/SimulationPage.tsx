import { EmptyModule } from "../../components/EmptyModule"
import { useDocumentTitle } from "../../hooks/useDocumentTitle"

export function SimulationPage() {
  useDocumentTitle("Simulation")

  return (
    <div>
      <p className="text-xs uppercase tracking-[0.16em] text-stone-500">Simulation</p>
      <h2 className="mt-1 text-2xl font-semibold">Workshop simulation</h2>
      <p className="mt-2 max-w-2xl text-sm leading-6 text-stone-600">
        The original calculation workflows will be specified after CRM is finished. No charts are
        shown, because those rules have not been transcribed yet.
      </p>
      <div className="mt-6">
        <EmptyModule
          title="No simulation yet"
          body="This module stays empty until the current application's simulation pages and calculations have been read. Estimates will not be presented as financial records."
        />
      </div>
    </div>
  )
}
