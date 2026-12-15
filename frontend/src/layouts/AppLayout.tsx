import { NavLink, Outlet, useLocation } from "react-router"

const links = [
  { to: "/", label: "Overview", match: (path: string) => path === "/" },
  { to: "/setup", label: "Setup", match: (path: string) => path.startsWith("/setup") },
  { to: "/crm/enquiries", label: "CRM", match: (path: string) => path.startsWith("/crm") },
  {
    to: "/simulation",
    label: "Simulation",
    match: (path: string) => path.startsWith("/simulation"),
  },
]

export function AppLayout() {
  const { pathname } = useLocation()

  return (
    <div className="min-h-screen md:grid md:grid-cols-[240px_1fr]">
      <aside className="border-b border-white/10 bg-[#050506] bg-[radial-gradient(circle_at_0_100%,rgba(242,106,27,0.14),transparent_55%)] text-[#b9bdd4] md:border-b-0 md:border-r">
        <div className="px-5 py-5">
          <p className="font-display text-[17px] font-semibold leading-none tracking-[0.2px] text-white">Black'N'Round</p>
        </div>
        <nav className="flex gap-1 overflow-x-auto px-3 pb-3 md:block md:px-3 md:pb-6">
          {links.map((link) => {
            const active = link.match(pathname)
            return (
              <NavLink
                key={link.to}
                to={link.to}
                className={`block whitespace-nowrap rounded-[10px] px-3 py-2 text-sm focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-[#f26a1b] ${
                  active
                    ? "bg-gradient-to-br from-[#f26a1b] to-[#ff8f3f] font-semibold text-white shadow-[0_4px_14px_rgba(242,106,27,0.35)]"
                    : "text-[#b9bdd4] hover:bg-white/[0.06] hover:text-white"
                }`}
              >
                {link.label}
              </NavLink>
            )
          })}
        </nav>
      </aside>
      <div className="min-w-0">
        <main
          className={`mx-auto px-4 py-6 md:px-8 md:py-8 ${pathname.startsWith("/crm") ? "max-w-none" : "max-w-5xl"}`}
        >
          <Outlet />
        </main>
      </div>
    </div>
  )
}
