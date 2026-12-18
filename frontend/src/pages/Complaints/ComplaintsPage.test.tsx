import { render, screen } from "@testing-library/react"
import { MemoryRouter } from "react-router"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { AuthProvider } from "../../auth/AuthContext"
import { fetchSession } from "../../services/auth"
import { fetchComplaints } from "../../services/complaints"
import type { SessionUser } from "../../types/auth"
import { ComplaintsPage } from "./ComplaintsPage"

vi.mock("../../services/auth", () => ({
  fetchBootstrapStatus: vi.fn(),
  bootstrapOwner: vi.fn(),
  fetchSession: vi.fn(),
  signIn: vi.fn(),
  signOut: vi.fn(),
  changePassword: vi.fn(),
}))

vi.mock("../../services/complaints", () => ({
  fetchComplaints: vi.fn(),
  saveComplaint: vi.fn(),
  updateComplaint: vi.fn(),
  lookupCustomer: vi.fn(),
  searchComplaintCustomers: vi.fn(),
}))

const session = vi.mocked(fetchSession)
const complaints = vi.mocked(fetchComplaints)

const owner: SessionUser = {
  id: 1,
  name: "Zidane Rahman",
  mobile: "9000000011",
  role: "owner",
  all_locations: true,
  location_ids: [],
  discount_cap: "15.00",
  must_change_password: false,
  modules: ["dashboard", "billing", "crm", "complaints"],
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
}

describe("Complaints", () => {
  beforeEach(() => {
    session.mockReset()
    complaints.mockReset()
    session.mockResolvedValue(owner)
    complaints.mockResolvedValue({
      open: 0,
      sent_to_brand: 0,
      resolved: 0,
      sales_recorded: false,
      brands: [{ code: "MRF", name: "MRF" }],
      sizes: ["185/65 R15"],
      rates: [{ brand_code: "MRF", brand_name: "MRF", complaints: 0, tyres_sold: 0, per_100: null }],
      items: [],
    })
  })

  it("shows the register form and honest empty metrics", async () => {
    render(
      <MemoryRouter>
        <AuthProvider>
          <ComplaintsPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByText("not yet sent to the brand")).toBeTruthy()
    expect(screen.getByRole("heading", { name: /Register a complaint/ })).toBeTruthy()
    expect(screen.getByPlaceholderText("Optional if the customer has no mobile")).toBeTruthy()
    expect(screen.getByPlaceholderText("Name, customer ID, source ID, or vehicle")).toBeTruthy()
    expect(screen.getByRole("button", { name: "Save complaint" })).toBeTruthy()
    expect(screen.getByText("Complaints per 100 tyres sold")).toBeTruthy()
    expect(screen.getByText("No tyre sales in the last 12 months.")).toBeTruthy()
    expect(screen.getByText("No complaints in the last 12 months.")).toBeTruthy()
  })
})
