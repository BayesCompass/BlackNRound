import { NavLink, Outlet, useLocation } from "react-router"
import { useDocumentTitle } from "../../hooks/useDocumentTitle"

const tabs = [
  { to: "/crm/enquiries", label: "Enquiries — Inbound" },
  { to: "/crm/pipeline", label: "Pipeline — Outbound" },
]

export function CrmLayout() {
  useDocumentTitle("CRM")
  const { pathname } = useLocation()

  return (
    <div>
      <p className="text-xs uppercase tracking-[0.16em] text-stone-500">CRM</p>
      <h2 className="mt-1 text-2xl font-semibold">Customer relationships</h2>
      <p className="mt-2 max-w-2xl text-sm leading-6 text-stone-600">
        Inbound enquiries and the outbound pipeline are separate workflows. Neither one is built yet,
        and this screen does not load customer records.
      </p>
      <div className="mt-6 flex gap-2 overflow-x-auto" role="tablist">
        {tabs.map((tab) => (
          <NavLink
            key={tab.to}
            to={tab.to}
            role="tab"
            aria-selected={pathname === tab.to}
            className={({ isActive }) =>
              `whitespace-nowrap rounded-md px-3 py-2 text-sm ${
                isActive ? "bg-[#161616] text-white" : "bg-white text-stone-700 ring-1 ring-black/10"
              }`
            }
          >
            {tab.label}
          </NavLink>
        ))}
      </div>
      <div className="mt-6">
        <Outlet />
      </div>
    </div>
  )
}
