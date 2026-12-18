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
        className="subtabs"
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
            className={({ isActive }) => (isActive ? "on" : undefined)}
          >
            {tab.label}
          </NavLink>
        ))}
      </div>
      <Outlet />
    </div>
  )
}
