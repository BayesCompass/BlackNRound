import { useRef, type KeyboardEvent } from "react"
import { NavLink, Outlet, useLocation, useNavigate } from "react-router"
import { useDocumentTitle } from "../../hooks/useDocumentTitle"

const tabs = [
  { to: "/crm/enquiries", label: "Enquiries" },
  { to: "/crm/pipeline", label: "Pipeline" },
]

export function CrmLayout() {
  useDocumentTitle("CRM")
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const tabListRef = useRef<HTMLDivElement>(null)

  function onTabListKeyDown(event: KeyboardEvent<HTMLDivElement>) {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") {
      return
    }
    const list = tabListRef.current
    const active = document.activeElement
    if (!list || !(active instanceof HTMLElement) || active.getAttribute("role") !== "tab" || !list.contains(active)) {
      return
    }
    const links = [...list.querySelectorAll<HTMLAnchorElement>('[role="tab"]')]
    const index = links.indexOf(active as HTMLAnchorElement)
    if (index === -1) {
      return
    }
    event.preventDefault()
    const next = event.key === "ArrowRight" ? (index + 1) % links.length : (index - 1 + links.length) % links.length
    navigate(tabs[next].to)
    links[next]?.focus()
  }

  return (
    <div>
      <div
        ref={tabListRef}
        className="mb-[18px] flex gap-1.5 overflow-x-auto"
        role="tablist"
        aria-label="CRM"
        onKeyDown={onTabListKeyDown}
      >
        {tabs.map((tab) => (
          <NavLink
            key={tab.to}
            to={tab.to}
            role="tab"
            aria-selected={pathname === tab.to}
            className={({ isActive }) =>
              `whitespace-nowrap rounded-full border px-3.5 py-2 text-[13.5px] ${
                isActive
                  ? "border-[#e6e8f1] bg-white font-semibold text-[#23253a] shadow-[0_1px_2px_rgba(22,26,52,0.05),0_6px_20px_rgba(22,26,52,0.05)]"
                  : "border-transparent text-[#6c7088] hover:bg-white hover:text-[#23253a]"
              }`
            }
          >
            {tab.label}
          </NavLink>
        ))}
      </div>
      <div className="mt-4">
        <Outlet />
      </div>
    </div>
  )
}
