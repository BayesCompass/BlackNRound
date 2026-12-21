import { useEffect, useRef, useState } from "react"
import { NavLink, Outlet, useLocation, useNavigate } from "react-router"
import { useAuth } from "../auth/AuthContext"
import { MODULE_PATHS, roleLabel } from "../auth/moduleAccess"

const ICONS: Record<string, string[]> = {
  dashboard: ["M4 13h6V4H4zM14 20h6v-9h-6zM4 20h6v-4H4zM14 4v4h6V4z"],
  billing: ["M6 3h12v18l-3-2-3 2-3-2-3 2zM9 8h6M9 12h6M9 16h3"],
  crm: ["M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8zM2 21v-1a6 6 0 0 1 12 0v1M16 3.5a4 4 0 0 1 0 7.5M22 21v-1a6 6 0 0 0-4-5.6"],
  complaints: ["M12 9v4M12 17h.01M10.3 3.9L1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"],
  products: ["M3 12l9-9h8v8l-9 9zM16 8h.01"],
  inward: ["M12 3v12M7 10l5 5 5-5M4 19h16"],
  analytics: ["M4 20V10M10 20V4M16 20v-7M22 20H2"],
  simulation: ["M3 3v18h18M7 15l4-4 3 3 6-6"],
  accounts: ["M4 4h12l4 4v12H4zM16 4v4h4M8 13h8M8 17h5M8 9h4"],
  settings: [
    "M12 15a3 3 0 1 0 0-6 3 3 0 0 0 0 6z",
    "M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z",
  ],
}

function pageTitle(pathname: string): string {
  if (pathname.startsWith("/billing")) {
    return "Billing"
  }
  const item = MODULE_PATHS.find((entry) => entry.match(pathname))
  return item?.label ?? "Page not found"
}

function initials(code: string, name: string): string {
  const fromCode = code.trim().toUpperCase()
  if (fromCode) {
    return fromCode.slice(0, 2)
  }
  const parts = name.trim().split(/\s+/).filter(Boolean)
  if (parts.length >= 2) {
    return `${parts[0][0] ?? ""}${parts[1][0] ?? ""}`.toUpperCase()
  }
  return (name.trim().slice(0, 2) || "BN").toUpperCase()
}

export function AppLayout() {
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const { user, logout, demoMode } = useAuth()
  const [menuOpen, setMenuOpen] = useState(false)
  const [profileOpen, setProfileOpen] = useState(false)
  const menuRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    setMenuOpen(false)
  }, [pathname])

  useEffect(() => {
    if (!profileOpen) {
      return
    }
    function onKey(event: KeyboardEvent) {
      if (event.key === "Escape") {
        setProfileOpen(false)
      }
    }
    document.addEventListener("keydown", onKey)
    return () => document.removeEventListener("keydown", onKey)
  }, [profileOpen])

  useEffect(() => {
    function onDoc(event: MouseEvent) {
      if (!menuRef.current?.contains(event.target as Node)) {
        setMenuOpen(false)
      }
    }
    document.addEventListener("mousedown", onDoc)
    return () => document.removeEventListener("mousedown", onDoc)
  }, [])

  const modules = user?.modules ?? []
  const visible = user ? MODULE_PATHS.filter((item) => modules.includes(item.module)) : MODULE_PATHS
  const tradeName = user?.trade_name?.trim() || "Black'N'Round"
  const short = initials(user?.short_code ?? "", tradeName)
  const canManageUsers = Boolean(user?.actions.includes("staff"))

  return (
    <div className="app-shell">
      <aside className="side">
        <div className="brandmark">
          <img className="logo" src="/brand-logo.jpg" alt="Black'N'Round" />
          <div className="tag2">Reimagining Tyre Retailing</div>
          <div className="by">by Bayes Compass</div>
        </div>
        <nav className="nav" aria-label="Main">
          {visible.map((item) => (
            <NavLink key={item.to} to={item.to} className={item.match(pathname) ? "on" : undefined} end={item.to === "/"}>
              <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                {(ICONS[item.module] ?? []).map((d) => (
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
          {user ? (
            <div className="account" ref={menuRef}>
              <button
                type="button"
                className="dealer"
                title="Signed in user"
                aria-haspopup="menu"
                aria-expanded={menuOpen}
                onClick={() => setMenuOpen((open) => !open)}
              >
                {user.logo ? <img className="dealer-logo" src={user.logo} alt="" /> : <i>{short}</i>}
                <div>
                  <b>{tradeName}</b>
                  <span>
                    {user.name} · {roleLabel(user.role)}
                  </span>
                </div>
                <span className="dealer-caret" aria-hidden="true">
                  ▾
                </span>
              </button>
              {menuOpen ? (
                <div className="account-menu" role="menu">
                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => {
                      setMenuOpen(false)
                      setProfileOpen(true)
                    }}
                  >
                    My Profile
                  </button>
                  {demoMode ? null : (
                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => {
                        setMenuOpen(false)
                        navigate("/change-password")
                      }}
                    >
                      Change Password
                    </button>
                  )}
                  {canManageUsers ? (
                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => {
                        setMenuOpen(false)
                        navigate("/settings?tab=users")
                      }}
                    >
                      User Management
                    </button>
                  ) : null}
                  {demoMode ? null : (
                    <button
                      type="button"
                      role="menuitem"
                      onClick={() => {
                        setMenuOpen(false)
                        void logout().then(() => navigate("/", { replace: true }))
                      }}
                    >
                      Sign Out
                    </button>
                  )}
                </div>
              ) : null}
            </div>
          ) : null}
        </header>
        <Outlet />
      </div>
      {profileOpen && user ? (
        <div
          className="modal"
          onClick={(event) => {
            if (event.target === event.currentTarget) {
              setProfileOpen(false)
            }
          }}
        >
          <div className="box" role="dialog" aria-labelledby="profile-title" aria-modal="true">
            <div className="row" style={{ marginBottom: 12 }}>
              <div>
                <div className="lbl">My profile</div>
                <h2 id="profile-title" style={{ margin: "2px 0 0", fontFamily: "var(--font-display)" }}>
                  {user.name}
                </h2>
              </div>
              <span className="sp" />
              <button className="btn" type="button" onClick={() => setProfileOpen(false)}>
                Close
              </button>
            </div>
            <div className="form">
              <div className="f">
                <label>Role</label>
                <input value={roleLabel(user.role)} readOnly />
              </div>
              <div className="f">
                <label>Mobile</label>
                <input value={user.mobile} readOnly />
              </div>
              <div className="f">
                <label>Workshop</label>
                <input value={tradeName} readOnly />
              </div>
            </div>
          </div>
        </div>
      ) : null}
    </div>
  )
}
