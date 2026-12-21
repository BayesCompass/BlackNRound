import { render, screen } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { AppLayout } from "../layouts/AppLayout"
import { fetchDashboard } from "../services/dashboard"
import { fetchDemoMode } from "../services/demo"
import { fetchSession } from "../services/auth"
import { OverviewPage } from "../pages/OverviewPage"
import { AuthProvider } from "./AuthContext"
import { DemoAuthScreen } from "./DemoAuthScreen"
import { RequireAuth } from "./RequireAuth"

vi.mock("../services/auth", () => ({
  fetchBootstrapStatus: vi.fn(),
  bootstrapOwner: vi.fn(),
  fetchSession: vi.fn(),
  signIn: vi.fn(),
  signOut: vi.fn(),
  changePassword: vi.fn(),
}))

vi.mock("../services/demo", () => ({
  fetchDemoMode: vi.fn(),
}))

vi.mock("../services/dashboard", () => ({
  fetchDashboard: vi.fn(),
}))

const session = vi.mocked(fetchSession)
const demo = vi.mocked(fetchDemoMode)
const dashboard = vi.mocked(fetchDashboard)

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <Routes>
          <Route
            path="/login"
            element={
              <DemoAuthScreen>
                <div>Mobile number and password</div>
              </DemoAuthScreen>
            }
          />
          <Route
            path="/change-password"
            element={
              <DemoAuthScreen>
                <div>Change password form</div>
              </DemoAuthScreen>
            }
          />
          <Route element={<AppLayout />}>
            <Route index element={<OverviewPage />} />
            <Route element={<RequireAuth />}>
              <Route path="billing" element={<div>Billing records</div>} />
              <Route path="crm/enquiries" element={<div>CRM enquiries</div>} />
              <Route path="crm/pipeline" element={<div>Pipeline board</div>} />
              <Route path="simulation" element={<div>Simulation forecast</div>} />
              <Route path="setup" element={<div>Dealer setup</div>} />
              <Route path="analytics" element={<div>Analytics figures</div>} />
              <Route path="settings" element={<div>Workshop settings</div>} />
            </Route>
          </Route>
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  )
}

describe("Local demo mode", () => {
  beforeEach(() => {
    session.mockReset()
    demo.mockReset()
    dashboard.mockReset()
    demo.mockResolvedValue(true)
    session.mockResolvedValue({
      id: 1,
      name: "Test Owner",
      mobile: "9000000091",
      role: "owner",
      all_locations: true,
      location_ids: [],
      discount_cap: "15.00",
      must_change_password: true,
      modules: [],
      actions: [],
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
      trade_name: "Black'N'Round",
      short_code: "BN",
      logo: null,
    })
    dashboard.mockResolvedValue({
      see_cost: true,
      setup: null,
      kpis: [],
      gst: null,
      reminders: [],
      schemes: [],
    })
  })

  it("opens the dashboard and does not show a sign-in form", async () => {
    renderAt("/")
    expect(await screen.findByText("Sales, collection, schemes and stock, as of now.")).toBeTruthy()
    expect(screen.queryByText("Mobile number and password")).toBeNull()
    expect(screen.queryByRole("link", { name: "Sign in" })).toBeNull()
  })

  it("sends /login and /change-password to the dashboard", async () => {
    const login = renderAt("/login")
    expect(await screen.findByText("Sales, collection, schemes and stock, as of now.")).toBeTruthy()
    expect(screen.queryByText("Mobile number and password")).toBeNull()
    login.unmount()

    renderAt("/change-password")
    expect(await screen.findByText("Sales, collection, schemes and stock, as of now.")).toBeTruthy()
    expect(screen.queryByText("Change password form")).toBeNull()
  })

  it("opens workshop modules without a password change or role block", async () => {
    for (const [path, label] of [
      ["/billing", "Billing records"],
      ["/crm/enquiries", "CRM enquiries"],
      ["/crm/pipeline", "Pipeline board"],
      ["/simulation", "Simulation forecast"],
      ["/setup", "Dealer setup"],
      ["/analytics", "Analytics figures"],
      ["/settings", "Workshop settings"],
    ] as const) {
      const view = renderAt(path)
      expect(await screen.findByText(label)).toBeTruthy()
      view.unmount()
    }
  })
})
