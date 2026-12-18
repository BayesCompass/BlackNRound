import type { ReactNode } from "react"
import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { MemoryRouter } from "react-router"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { AuthProvider } from "../../auth/AuthContext"
import { fetchSession } from "../../services/auth"
import { fetchAnalytics } from "../../services/analytics"
import type { SessionUser } from "../../types/auth"
import type { AnalyticsBoard } from "../../types/analytics"
import { AnalyticsPage } from "./AnalyticsPage"

vi.mock("../../services/auth", () => ({
  fetchBootstrapStatus: vi.fn(),
  bootstrapOwner: vi.fn(),
  fetchSession: vi.fn(),
  signIn: vi.fn(),
  signOut: vi.fn(),
  changePassword: vi.fn(),
}))

vi.mock("../../services/analytics", () => ({
  fetchAnalytics: vi.fn(),
  logAnalyticsCall: vi.fn(),
}))

vi.mock("recharts", async () => {
  const actual = await vi.importActual<typeof import("recharts")>("recharts")
  return {
    ...actual,
    ResponsiveContainer: ({ children }: { children: ReactNode }) => <div>{children}</div>,
  }
})

const session = vi.mocked(fetchSession)
const analytics = vi.mocked(fetchAnalytics)

const owner: SessionUser = {
  id: 1,
  name: "Zidane Rahman",
  mobile: "9000000011",
  role: "owner",
  all_locations: true,
  location_ids: [],
  discount_cap: "15.00",
  must_change_password: false,
  modules: ["analytics"],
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
  trade_name: "Keane Tyres",
  short_code: "KT",
  logo: null,
}

const counter: SessionUser = {
  ...owner,
  role: "counter",
  capabilities: { ...owner.capabilities, analytics_scope: "stock", see_cost: false, see_margin: false },
}

function board(tab: AnalyticsBoard["tab"], empty = true): AnalyticsBoard {
  return {
    tab,
    period: { key: "fy", label: "This FY", start: "2026-04-01", end: "2026-12-18", days: 262 },
    see_cost: tab !== "stock" || true,
    scope: "full",
    filters: { brand: "all", size: "all", weekday: "all" },
    brands: [{ code: "MRF", name: "MRF" }],
    sizes: ["185/65 R15"],
    empty,
    profit: {
      lead: "No tyre sales in this period.",
      months: [],
      brands: [],
      sizes: [],
      schemes: [],
      points: { brand: [], size: [], sku: [] },
      totals: { units: 0, sales: 0, true_margin: 0 },
    },
    sales: {
      tyres: empty ? 0 : 1,
      tyre_sales: empty ? 0 : 6500,
      bills: empty ? 0 : 1,
      gst: empty ? 0 : 1170,
      collected: empty ? 0 : 7670,
      average_price: empty ? 0 : 6500,
      true_margin: 1500,
      margin_pct: 0.23,
      weekdays: [{ day: "Fri", tyres: empty ? 0 : 1 }],
      lost: [],
      by_size: [],
      by_brand: [],
      months: [],
      quarters: [],
    },
    customers: {
      customers: 0,
      bills: 0,
      new: 0,
      returning: 0,
      returning_share: 0,
      returning_sales: 0,
      sales: 0,
      months: [],
      segments: [],
      mix: [],
      avg_spend: 0,
      avg_tyre_bill: 0,
      avg_service_bill: 0,
      visits: 0,
      bands: [],
      to_call: [],
    },
    complaints: { count: 0, open: 0, resolved: 0 },
    stock: {
      tyres: 0,
      bought: 0,
      sold: 0,
      opening_in_stock: 0,
      ageing: 0,
      locations: [{ id: 1, name: "Shop" }],
      skus: [],
      brands: [],
      by_rim: [],
      by_size: [],
      lost_no_stock_qty: 0,
      lost_no_stock_customers: 0,
      stock_value: 0,
      gmroi: 0,
      turns: 0,
      orders: { purchase_placed: 0, purchase_received: 0, purchase_outstanding: 0, customer_placed: 0, customer_fulfilled: 0 },
    },
    service: {
      revenue: 0,
      prior_revenue: null,
      paid_jobs: 0,
      paid_value: 0,
      free_jobs: 0,
      free_value: 0,
      four_tyre_bills: 0,
      four_tyre_free: 0,
      jobs: 0,
      by_reason: [],
      by_brand: [],
      by_service: [],
    },
  }
}

describe("Analytics", () => {
  beforeEach(() => {
    session.mockReset()
    analytics.mockReset()
    session.mockResolvedValue(owner)
    analytics.mockImplementation(async (params) => board(params.tab))
  })

  it("shows the five tabs and an empty profitability period", async () => {
    render(
      <MemoryRouter>
        <AuthProvider>
          <AnalyticsPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByText("No tyre sales in this period.")).toBeTruthy()
    expect(screen.getByRole("button", { name: "Profitability" })).toBeTruthy()
    expect(screen.getByRole("button", { name: "Sales" })).toBeTruthy()
    expect(screen.getByRole("button", { name: "Customers" })).toBeTruthy()
    expect(screen.getByRole("button", { name: "Stock" })).toBeTruthy()
    expect(screen.getByRole("button", { name: "Service" })).toBeTruthy()
    expect(screen.getByText("No records in this period.")).toBeTruthy()
    expect(screen.getAllByText("No tyres sold in this period.").length).toBeGreaterThan(0)
  })

  it("reloads sales when the period changes", async () => {
    const user = userEvent.setup()
    render(
      <MemoryRouter>
        <AuthProvider>
          <AnalyticsPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    await screen.findByRole("button", { name: "Sales" })
    await user.click(screen.getByRole("button", { name: "Sales" }))
    expect(await screen.findByText("Tyres sold")).toBeTruthy()
    expect(screen.getByText("before GST · GST ₹0 · collected ₹0")).toBeTruthy()
    await user.selectOptions(screen.getByLabelText("Period"), "mtd")
    expect(analytics).toHaveBeenCalledWith(expect.objectContaining({ tab: "sales", period: "mtd" }))
  })

  it("limits a counter to stock and hides stock value", async () => {
    session.mockResolvedValue(counter)
    analytics.mockImplementation(async (params) => ({ ...board(params.tab), see_cost: false, scope: "stock" }))
    render(
      <MemoryRouter>
        <AuthProvider>
          <AnalyticsPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByText("Tyres in stock")).toBeTruthy()
    expect(screen.queryByRole("button", { name: "Profitability" })).toBeNull()
    expect(screen.queryByText("Stock value")).toBeNull()
  })

  it("shows a load error", async () => {
    analytics.mockRejectedValue(new Error("down"))
    render(
      <MemoryRouter>
        <AuthProvider>
          <AnalyticsPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByText("Analytics could not be loaded.")).toBeTruthy()
  })
})
