import { useDocumentTitle } from "../hooks/useDocumentTitle"

export function SectionPendingPage({ title }: { title: string }) {
  useDocumentTitle(title)
  return (
    <section className="card">
      <h2 className="m-0 text-[15px] font-semibold">{title}</h2>
      <p className="note mt-2">This section is not in this build yet. Dashboard, CRM, Simulation, and Settings are available.</p>
    </section>
  )
}
