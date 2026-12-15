import { NavLink, Outlet, useLocation } from "react-router"

type NavItem = {
  to: string
  label: string
  icon: string[]
  match: (path: string) => boolean
}

const items: NavItem[] = [
  {
    to: "/",
    label: "Dashboard",
    icon: ["M4 13h6V4H4zM14 20h6v-9h-6zM4 20h6v-4H4zM14 4v4h6V4z"],
    match: (path) => path === "/",
  },
  {
    to: "/billing",
    label: "Billing & Clienteling",
    icon: ["M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6M9 16h3"],
    match: (path) => path.startsWith("/billing"),
  },
  {
    to: "/crm/enquiries",
    label: "CRM",
    icon: ["M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 21v-1a6 6 0 0 1 12 0v1M16 3.5a4 4 0 0 1 0 7.5M22 21v-1a6 6 0 0 0-4-5.6"],
    match: (path) => path.startsWith("/crm"),
  },
  {
    to: "/complaints",
    label: "Complaints",
    icon: ["M12 9v4M12 17h.01M10.3 3.9L1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"],
    match: (path) => path.startsWith("/complaints"),
  },
  {
    to: "/products",
    label: "Products, Price & Schemes",
    icon: ["M3 12l9-9h8v8l-9 9zM16 8h.01"],
    match: (path) => path.startsWith("/products"),
  },
  {
    to: "/inward",
    label: "Inward & Invoices",
    icon: ["M12 3v12M7 10l5 5 5-5M4 19h16"],
    match: (path) => path.startsWith("/inward"),
  },
  {
    to: "/analytics",
    label: "Analytics",
    icon: ["M4 20V10M10 20V4M16 20v-7M22 20H2"],
    match: (path) => path.startsWith("/analytics"),
  },
  {
    to: "/simulation",
    label: "Simulation",
    icon: ["M3 3v18h18M7 15l4-4 3 3 6-6"],
    match: (path) => path.startsWith("/simulation"),
  },
  {
    to: "/accounts",
    label: "Accounts & GST",
    icon: ["M4 4h12l4 4v12H4zM16 4v4h4M8 13h8M8 17h5M8 9h4"],
    match: (path) => path.startsWith("/accounts"),
  },
  {
    to: "/setup",
    label: "Settings",
    icon: [
      "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
      "M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z",
    ],
    match: (path) => path.startsWith("/setup"),
  },
]

function pageTitle(pathname: string): string {
  const item = items.find((entry) => entry.match(pathname))
  return item?.label ?? "Page not found"
}

export function AppLayout() {
  const { pathname } = useLocation()

  return (
    <div className="app-shell">
      <aside className="side">
        <div className="brandmark">
          <img className="logo" src="/brand-logo.jpg" alt="Black'N'Round" />
          <div className="tag2">Reimagining Tyre Retailing</div>
          <div className="by">by Bayes Compass</div>
        </div>
        <nav className="nav" aria-label="Main">
          {items.map((item) => (
            <NavLink key={item.to} to={item.to} className={item.match(pathname) ? "on" : undefined}>
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                {item.icon.map((d) => (
                  <path key={d} d={d} />
                ))}
              </svg>
              <span>{item.label}</span>
            </NavLink>
          ))}
        </nav>
      </aside>
      <div className="work">
        <header className="top">
          <h1>{pageTitle(pathname)}</h1>
          <span className="sp" />
          <div className="dealer">
            <i>BN</i>
            <div>
              <b>Black'N'Round</b>
              <span>Workshop</span>
            </div>
          </div>
        </header>
        <Outlet />
      </div>
    </div>
  )
}
