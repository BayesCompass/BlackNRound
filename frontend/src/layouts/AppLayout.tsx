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
      <aside className="border-b border-black/10 bg-[#161616] text-[#f4f1eb] md:border-b-0 md:border-r">
        <div className="flex items-center gap-3 px-5 py-5">
          <span className="grid h-9 w-9 place-items-center rounded-full border-2 border-[#c7b18a]" aria-hidden="true" />
          <div>
            <p className="text-[11px] uppercase tracking-[0.18em] text-[#c7b18a]">Workshop</p>
            <p className="text-base font-semibold leading-5">Black'N'Round</p>
          </div>
        </div>
        <nav className="flex gap-1 overflow-x-auto px-3 pb-3 md:block md:px-3 md:pb-6">
          {links.map((link) => {
            const active = link.match(pathname)
            return (
              <NavLink
                key={link.to}
                to={link.to}
                className={`block whitespace-nowrap rounded-md px-3 py-2 text-sm ${
                  active ? "bg-white/10 text-white" : "text-white/70 hover:bg-white/5 hover:text-white"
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
