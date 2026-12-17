/** Maps browser paths to the module keys returned by GET /auth/me. */

export type ModuleKey =
  | "dashboard"
  | "billing"
  | "crm"
  | "complaints"
  | "products"
  | "inward"
  | "analytics"
  | "simulation"
  | "accounts"
  | "settings"

export const MODULE_PATHS: { module: ModuleKey; to: string; label: string; match: (path: string) => boolean }[] = [
  { module: "dashboard", to: "/", label: "Dashboard", match: (path) => path === "/" },
  { module: "billing", to: "/billing", label: "Billing & Clienteling", match: (path) => path.startsWith("/billing") },
  { module: "crm", to: "/crm/enquiries", label: "CRM", match: (path) => path.startsWith("/crm") },
  { module: "complaints", to: "/complaints", label: "Complaints", match: (path) => path.startsWith("/complaints") },
  {
    module: "products",
    to: "/products",
    label: "Products, Price & Schemes",
    match: (path) => path.startsWith("/products"),
  },
  { module: "inward", to: "/inward", label: "Inward & Invoices", match: (path) => path.startsWith("/inward") },
  { module: "analytics", to: "/analytics", label: "Analytics", match: (path) => path.startsWith("/analytics") },
  { module: "simulation", to: "/simulation", label: "Simulation", match: (path) => path.startsWith("/simulation") },
  { module: "accounts", to: "/accounts", label: "Accounts & GST", match: (path) => path.startsWith("/accounts") },
  {
    module: "settings",
    to: "/settings",
    label: "Settings",
    match: (path) => path.startsWith("/settings") || path.startsWith("/setup"),
  },
]

export function moduleForPath(pathname: string): ModuleKey | null {
  const hit = MODULE_PATHS.find((item) => item.match(pathname))
  return hit?.module ?? null
}

export function canOpenPath(modules: string[], pathname: string, role: string): boolean {
  if (pathname.startsWith("/setup")) {
    return role === "owner" || role === "manager"
  }
  if (pathname.startsWith("/change-password")) {
    return true
  }
  const moduleName = moduleForPath(pathname)
  if (moduleName === null) {
    return true
  }
  return modules.includes(moduleName)
}

export function firstAllowedPath(modules: string[]): string {
  const first = MODULE_PATHS.find((item) => modules.includes(item.module))
  return first?.to ?? "/login"
}

export function roleLabel(role: string): string {
  if (role === "owner") return "Owner"
  if (role === "manager") return "Manager"
  if (role === "counter") return "Counter"
  if (role === "accounts") return "Accounts"
  return role
}
