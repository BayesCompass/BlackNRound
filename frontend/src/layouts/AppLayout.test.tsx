import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { MemoryRouter, Route, Routes } from "react-router"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { AuthProvider } from "../auth/AuthContext"
import { fetchSession, signOut } from "../services/auth"
import type { SessionUser } from "../types/auth"
import { AppLayout } from "./AppLayout"

vi.mock("../services/auth", () => ({
  fetchBootstrapStatus: vi.fn(),
  bootstrapOwner: vi.fn(),
  fetchSession: vi.fn(),
  signIn: vi.fn(),
  signOut: vi.fn(),
  changePassword: vi.fn(),
}))

const session = vi.mocked(fetchSession)
const logout = vi.mocked(signOut)

function owner(partial: Partial<SessionUser> = {}): SessionUser {
  return {
    id: 1,
    name: "Zidane",
    mobile: "9000000011",
    role: "owner",
    all_locations: true,
    location_ids: [],
    discount_cap: "15.00",
    must_change_password: false,
    modules: ["dashboard", "billing", "crm", "products", "inward", "settings", "simulation"],
    actions: ["staff", "business", "locations", "suppliers"],
    capabilities: {
      analytics_scope: "full",
      see_cost: true,
      see_margin: true,
      see_supplier_bills: true,
      change_prices: true,
      give_discount: true,
      manage_staff: true,
      manage_business: true,
      manage_locations: true,
      manage_suppliers: true,
    },
    trade_name: "Keane Tyres",
    short_code: "KT",
    logo: null,
    ...partial,
  }
}

function renderShell(user: SessionUser) {
  session.mockResolvedValue(user)
  return render(
    <MemoryRouter initialEntries={["/"]}>
      <AuthProvider>
        <Routes>
          <Route element={<AppLayout />}>
            <Route index element={<div>Home</div>} />
            <Route path="login" element={<div>Login</div>} />
          </Route>
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  )
}

describe("App layout account menu", () => {
  beforeEach(() => {
    session.mockReset()
    logout.mockReset()
  })

  it("shows the signed-in name and role, and owner-only user management", async () => {
    const user = userEvent.setup()
    renderShell(owner())
    expect(await screen.findByText("Zidane · Owner")).toBeTruthy()
    expect(await screen.findByText("Keane Tyres")).toBeTruthy()
    await user.click(screen.getByTitle("Signed in user"))
    expect(screen.getByRole("menuitem", { name: "User Management" })).toBeTruthy()
    expect(screen.getByRole("menuitem", { name: "Sign Out" })).toBeTruthy()
  })

  it("keeps workshop navigation available when nobody is signed in", async () => {
    session.mockRejectedValue({ response: { status: 401 } })
    render(
      <MemoryRouter initialEntries={["/"]}>
        <AuthProvider>
          <Routes>
            <Route element={<AppLayout />}>
              <Route index element={<div>Home</div>} />
            </Route>
          </Routes>
        </AuthProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByRole("link", { name: "Dashboard" })).toBeTruthy()
    expect(screen.getByRole("link", { name: "Billing & Clienteling" })).toBeTruthy()
    expect(screen.queryByRole("link", { name: "Sign in" })).toBeNull()
    expect(screen.queryByTitle("Signed in user")).toBeNull()
  })

  it("hides modules the role cannot open", async () => {
    renderShell(
      owner({
        name: "Rahul",
        role: "counter",
        modules: ["billing", "crm", "complaints", "analytics"],
        actions: [],
        capabilities: {
          analytics_scope: "stock",
          see_cost: false,
          see_margin: false,
          see_supplier_bills: false,
          change_prices: false,
          give_discount: true,
          manage_staff: false,
          manage_business: false,
          manage_locations: false,
          manage_suppliers: false,
        },
      }),
    )
    expect(await screen.findByText("Rahul · Counter")).toBeTruthy()
    expect(screen.queryByRole("link", { name: "Inward & Invoices" })).toBeNull()
    expect(screen.queryByRole("link", { name: "Settings" })).toBeNull()
    expect(screen.getByRole("link", { name: "CRM" })).toBeTruthy()
  })
})
