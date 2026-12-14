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
    <div
      className="-mx-4 -my-6 min-h-screen bg-[#f1f2f8] px-4 py-6 text-[#23253a] md:-mx-8 md:-my-8 md:px-8 md:py-8"
      style={{ fontFamily: '"Segoe UI", system-ui, sans-serif' }}
    >
      <h2 className="text-2xl font-semibold">CRM</h2>
      <div
        ref={tabListRef}
        className="mt-4 flex gap-2 overflow-x-auto"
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
              `whitespace-nowrap rounded-md px-3 py-2 text-sm ${
                isActive ? "bg-[#f26a1b] text-white" : "bg-white text-[#23253a] ring-1 ring-[#e6e8f1]"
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
