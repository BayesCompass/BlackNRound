import { render, screen } from "@testing-library/react"
import { MemoryRouter } from "react-router"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { AuthProvider } from "../../auth/AuthContext"
import { fetchSession } from "../../services/auth"
import { fetchComplaintPurchaseHistory, fetchComplaints, saveComplaint, searchComplaintCustomers } from "../../services/complaints"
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
  fetchComplaintPurchaseHistory: vi.fn(),
  searchComplaintCustomers: vi.fn(),
}))

const session = vi.mocked(fetchSession)
const complaints = vi.mocked(fetchComplaints)
const history = vi.mocked(fetchComplaintPurchaseHistory)
const save = vi.mocked(saveComplaint)
const search = vi.mocked(searchComplaintCustomers)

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
    history.mockReset()
    save.mockReset()
    search.mockReset()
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
    expect(screen.getByLabelText("Invoice")).toBeTruthy()
    expect(screen.getByRole("button", { name: "Save complaint" })).toHaveProperty("disabled", true)
  })

  it("loads invoices and saves the selected tyre", async () => {
    history.mockResolvedValue({
      customer: {
        id: 9,
        name: "Meera Nair",
        mobile: "9876500801",
        segment: "Private",
        gstin: "",
        email: "",
        vehicles: [{ vehicle_no: "KL 07 CD 1001", model: "i20", size: "", odometer: null }],
      },
      page: 1,
      page_size: 100,
      total: 2,
      bills: [
        {
          id: 22,
          number: "BNR-22",
          date: "2026-12-02",
          vehicle_no: "KL 07 CD 1001",
          model: "i20",
          odometer: null,
          taxable: 6500,
          gst: 1170,
          total: 7670,
          payment_mode: "UPI",
          paid_amount: 7670,
          paid_on: "2026-12-02",
          service_only: false,
          lines: [
            {
              id: 44,
              brand_code: "MRF",
              brand_name: "MRF",
              pattern: "ZLX",
              size: "185/65 R15",
              quantity: 4,
              price: 6500,
              amount: 6500,
              gst_rate: 18,
              hsn: "4011",
            },
          ],
          services: [],
        },
        {
          id: 21,
          number: "BNR-21",
          date: "2026-12-01",
          vehicle_no: "KL 07 CD 1001",
          model: "i20",
          odometer: null,
          taxable: 550,
          gst: 99,
          total: 649,
          payment_mode: "Cash",
          paid_amount: 649,
          paid_on: "2026-12-01",
          service_only: true,
          lines: [],
          services: [],
        },
      ],
    })
    save.mockResolvedValue({
      open: 1,
      sent_to_brand: 0,
      resolved: 0,
      sales_recorded: true,
      brands: [{ code: "MRF", name: "MRF" }],
      sizes: ["185/65 R15"],
      rates: [{ brand_code: "MRF", brand_name: "MRF", complaints: 1, tyres_sold: 1, per_100: 100 }],
      items: [
        {
          id: 5,
          date: "2026-12-21",
          customer: "Meera Nair",
          phone: "9876500801",
          vehicle: "KL 07 CD 1001",
          brand_code: "MRF",
          size: "185/65 R15",
          pattern: "ZLX",
          sales_bill_id: 22,
          sales_bill_line_id: 44,
          invoice_number: "BNR-22",
          reason: "Cut or bulge",
          note: "",
          status: "Open",
          resolution: "",
          resolved_on: null,
        },
      ],
    })
    render(
      <MemoryRouter>
        <AuthProvider>
          <ComplaintsPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    const phone = await screen.findByPlaceholderText("Optional if the customer has no mobile")
    phone.dispatchEvent(new Event("focus"))
    const { default: userEvent } = await import("@testing-library/user-event")
    const user = userEvent.setup()
    await user.type(phone, "9876500801")
    expect(await screen.findByText("Meera Nair · KL 07 CD 1001")).toBeTruthy()
    await user.selectOptions(screen.getByLabelText("Invoice"), "21")
    expect(screen.getByText("This invoice has no tyre purchase and cannot be used for a tyre complaint.")).toBeTruthy()
    expect(screen.getByRole("option", { name: /BNR-22 · 2026-12-02 · 1 tyre line · 4 tyres/ })).toBeTruthy()
    await user.selectOptions(screen.getByLabelText("Invoice"), "22")
    await user.click(screen.getByRole("button", { name: /MRF ZLX 185\/65 R15/ }))
    expect(screen.getByText("MRF · ZLX · 185/65 R15")).toBeTruthy()
    await user.click(screen.getByRole("button", { name: "Save complaint" }))
    expect(save).toHaveBeenCalledWith({
      customer_id: 9,
      phone: "9876500801",
      sales_bill_id: 22,
      sales_bill_line_id: 44,
      reason: "Cut or bulge",
      note: "",
    })
    expect(await screen.findByText("BNR-22")).toBeTruthy()
  })

  it("searches a 10-digit mobile and lists an exact customer id first", async () => {
    search.mockImplementation(async (query: string) => {
      if (query === "6100000075" || query === "SYN0075" || query === "Chitra Nair") {
        return { items: [{ id: 20, name: "Chitra Nair SYN0075", mobile: "6100000075", source_customer_id: "SYN0075" }] }
      }
      if (query === "20") {
        return {
          items: [
            { id: 20, name: "Chitra Nair SYN0075", mobile: "6100000075", source_customer_id: "SYN0075" },
            { id: 244, name: "Asha Sethi SYN0121", mobile: "6100000121", source_customer_id: "SYN0121" },
          ],
        }
      }
      if (query === "SYN0001") {
        return { items: [{ id: 351, name: "Asha Kurup SYN0001", mobile: null, source_customer_id: "SYN0001" }] }
      }
      return { items: [] }
    })
    render(
      <MemoryRouter>
        <AuthProvider>
          <ComplaintsPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    const find = await screen.findByLabelText("Find customer")
    const { default: userEvent } = await import("@testing-library/user-event")
    const user = userEvent.setup()
    await user.type(find, "6100000075")
    expect(await screen.findByRole("button", { name: /Chitra Nair SYN0075 · SYN0075 · 6100000075/ })).toBeTruthy()
    await user.clear(find)
    await user.type(find, "20")
    const matches = await screen.findAllByRole("button", { name: /SYN0075|SYN0121/ })
    expect(matches[0].textContent).toContain("Chitra Nair SYN0075")
    await user.clear(find)
    await user.type(find, "SYN0001")
    expect(await screen.findByRole("button", { name: /Asha Kurup SYN0001 · SYN0001 · Number unavailable/ })).toBeTruthy()
  })
})
