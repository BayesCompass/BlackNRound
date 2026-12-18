import { render, screen } from "@testing-library/react"
import { MemoryRouter } from "react-router"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { AuthProvider } from "../auth/AuthContext"
import { fetchSession } from "../services/auth"
import { fetchDashboard } from "../services/dashboard"
import type { SessionUser } from "../types/auth"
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

const owner: SessionUser = {
  id: 1,
  name: "Zidane Rahman",
  mobile: "9000000011",
  role: "owner",
  all_locations: true,
  location_ids: [],
  discount_cap: "15.00",
  must_change_password: false,
  modules: ["dashboard", "billing", "crm", "complaints", "products", "inward", "analytics", "simulation", "accounts", "settings"],
  actions: ["staff", "business"],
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
}

describe("Dashboard", () => {
  beforeEach(() => {
    session.mockReset()
    dashboard.mockReset()
    session.mockResolvedValue(owner)
    dashboard.mockResolvedValue({
      see_cost: true,
      setup: { done: 1, total: 4, next: "biz" },
      kpis: [
        { label: "Sales this month", value: null, detail: "No bills recorded yet", available: false, to: "/analytics", icon: "tyre", tone: "accent" },
        { label: "Sales this FY", value: null, detail: "No bills recorded yet", available: false, to: "/analytics", icon: "repeat", tone: "amber" },
        { label: "Received this month", value: null, detail: "No receipts recorded yet", available: false, to: "/", icon: "rupee", tone: "accent" },
        { label: "Due to us", value: null, detail: "No credit bills recorded yet", available: false, to: "/", icon: "users", tone: "purple" },
        { label: "Due by us", value: "₹0", detail: "₹0 overdue · 0 supplier invoices", available: true, to: "/inward", icon: "truck", tone: "amber" },
        { label: "Service revenue", value: null, detail: "No service bills recorded yet", available: false, to: "/analytics", icon: "rupee", tone: "purple" },
        { label: "Stock value", value: "₹0", detail: "0 tyres at landing cost", available: true, to: "/analytics", icon: "box", tone: "accent" },
        { label: "Customers this month", value: null, detail: "No bills recorded yet", available: false, to: "/analytics", icon: "users", tone: "purple" },
        { label: "Vehicles serviced", value: null, detail: "No service visits recorded yet", available: false, to: "/analytics", icon: "wrench", tone: "slate" },
        { label: "Open complaints", value: null, detail: "Complaints are not recorded yet", available: false, to: "/complaints", icon: "alert", tone: "slate" },
      ],
      gst: {
        items: [{ form: "GSTR-1", period: "November 2026", due_label: "11 Dec 26" }],
        days: 4,
        soon: true,
      },
      reminders: [],
      schemes: [],
    })
  })

  it("shows the HTML dashboard sections and does not invent sales figures", async () => {
    render(
      <MemoryRouter>
        <AuthProvider>
          <OverviewPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByRole("heading", { name: /Good (morning|afternoon|evening), Zidane/ })).toBeTruthy()
    expect(screen.getByText("Sales, collection, schemes and stock, as of now.")).toBeTruthy()
    expect(screen.getByText("Finish in Settings →")).toBeTruthy()
    expect(screen.getByRole("heading", { name: /At a glance/ })).toBeTruthy()
    for (const label of [
      "Sales this month",
      "Sales this FY",
      "Received this month",
      "Due to us",
      "Due by us",
      "Service revenue",
      "Stock value",
      "Customers this month",
      "Vehicles serviced",
      "Open complaints",
    ]) {
      expect(screen.getByText(label)).toBeTruthy()
    }
    expect(screen.getAllByText("No bills recorded yet").length).toBeGreaterThan(0)
    expect(screen.queryByText("Connection")).toBeNull()
    expect(screen.getByText("GST due")).toBeTruthy()
    expect(screen.getByRole("link", { name: "Summary for CA →" })).toBeTruthy()
    expect(screen.getByRole("heading", { name: /Scheme targets/ })).toBeTruthy()
    expect(screen.getByText("Every running target is already reached.")).toBeTruthy()
    expect(screen.getByRole("link", { name: "All schemes →" })).toBeTruthy()
  })
})
