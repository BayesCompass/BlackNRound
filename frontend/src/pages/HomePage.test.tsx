import { render, screen } from "@testing-library/react"
import { MemoryRouter, Route, Routes } from "react-router"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { AuthProvider } from "../auth/AuthContext"
import { RequireAuth } from "../auth/RequireAuth"
import { AppLayout } from "../layouts/AppLayout"
import { fetchSession } from "../services/auth"
import { fetchDashboard } from "../services/dashboard"
import { OverviewPage } from "./OverviewPage"

vi.mock("../services/auth", () => ({
  fetchBootstrapStatus: vi.fn(),
  bootstrapOwner: vi.fn(),
  fetchSession: vi.fn(),
  signIn: vi.fn(),
  signOut: vi.fn(),
  changePassword: vi.fn(),
}))

vi.mock("../services/dashboard", () => ({
  fetchDashboard: vi.fn(),
}))

const session = vi.mocked(fetchSession)
const dashboard = vi.mocked(fetchDashboard)

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<div>Sign in page</div>} />
          <Route element={<AppLayout />}>
            <Route index element={<OverviewPage />} />
            <Route element={<RequireAuth />}>
              <Route path="billing" element={<div>Billing records</div>} />
              <Route path="crm/enquiries" element={<div>CRM enquiries</div>} />
            </Route>
          </Route>
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  )
}

describe("Open workshop access", () => {
  beforeEach(() => {
    session.mockReset()
    dashboard.mockReset()
    session.mockRejectedValue({ response: { status: 401 } })
    dashboard.mockResolvedValue({
      see_cost: true,
      setup: null,
      kpis: [],
      gst: null,
      reminders: [],
      schemes: [],
    })
  })

  it("opens the dashboard and loads its data without a sign-in screen", async () => {
    renderAt("/")
    expect(await screen.findByText("Sales, collection, schemes and stock, as of now.")).toBeTruthy()
    expect(dashboard).toHaveBeenCalled()
    expect(screen.queryByText("Sign in to open the workshop")).toBeNull()
    expect(screen.queryByText("Sign in page")).toBeNull()
    expect(screen.getByRole("link", { name: "Billing & Clienteling" })).toBeTruthy()
    expect(screen.getByRole("link", { name: "CRM" })).toBeTruthy()
  })

  it("keeps business pages open without sending the visitor to sign-in", async () => {
    renderAt("/billing")
    expect(await screen.findByText("Billing records")).toBeTruthy()
    expect(screen.queryByText("Sign in page")).toBeNull()
  })
})
