import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { MemoryRouter } from "react-router"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { AuthProvider } from "../../auth/AuthContext"
import { fetchSession } from "../../services/auth"
import { fetchBilling, fetchBills, lookupCustomer, saveBill } from "../../services/billing"
import type { SessionUser } from "../../types/auth"
import { BillingPage } from "./BillingPage"

vi.mock("../../services/auth", () => ({
  fetchBootstrapStatus: vi.fn(),
  bootstrapOwner: vi.fn(),
  fetchSession: vi.fn(),
  signIn: vi.fn(),
  signOut: vi.fn(),
  changePassword: vi.fn(),
}))

vi.mock("../../services/billing", () => ({
  fetchBilling: vi.fn(),
  fetchBills: vi.fn(),
  lookupCustomer: vi.fn(),
  saveBill: vi.fn(),
  saveLostSale: vi.fn(),
  fetchBill: vi.fn(),
}))

const session = vi.mocked(fetchSession)
const billing = vi.mocked(fetchBilling)
const bills = vi.mocked(fetchBills)
const lookup = vi.mocked(lookupCustomer)
const save = vi.mocked(saveBill)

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

describe("Billing", () => {
  beforeEach(() => {
    session.mockReset()
    billing.mockReset()
    bills.mockReset()
    lookup.mockReset()
    save.mockReset()
    lookup.mockRejectedValue(new Error("new customer"))
    session.mockResolvedValue(owner)
    billing.mockResolvedValue({
      discount_cap: "15.00",
      see_cost: true,
      see_margin: true,
      home_state: "32",
      sizes: ["185/65 R15"],
      brands: [{ code: "MRF", name: "MRF", color: "#579bfc" }],
      products: [
        {
          id: 7,
          brand_code: "MRF",
          brand_name: "MRF",
          size: "185/65 R15",
          pattern: "ZLX",
          selling: 6500,
          rsp: 7000,
          stock: 4,
          gst_rate: 18,
          hsn: "4011 10",
        },
      ],
      services: [{ name: "Alignment", unit: "per car", by_class: true, flat_price: 0, hatch: 450, sedan: 550, muv: 750, suv: 750 }],
      free_rule: { min_tyres: 4, follow_up_days: 30, services: ["Alignment", "Balancing"] },
    })
    bills.mockResolvedValue({ items: [] })
  })

  it("shows the new bill steps and an empty history", async () => {
    render(
      <MemoryRouter>
        <AuthProvider>
          <BillingPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByRole("button", { name: "New bill" })).toBeTruthy()
    expect(screen.getByRole("button", { name: "Bill history" })).toBeTruthy()
    expect(screen.getByText("Customer & vehicle")).toBeTruthy()
    expect(screen.getByPlaceholderText("10-digit mobile")).toBeTruthy()
    expect(screen.getByText("Suggested tyres")).toBeTruthy()
    expect(screen.getByRole("button", { name: "Generate bill" })).toBeTruthy()
    for (const method of ["Cash", "UPI", "Card", "Bank transfer", "Cheque"]) {
      expect(screen.getByRole("button", { name: method })).toBeTruthy()
    }
    await userEvent.click(screen.getByRole("button", { name: "Cheque" }))
    expect(screen.getByText("Bill total · paid by Cheque")).toBeTruthy()
    await userEvent.click(screen.getByRole("button", { name: "Bill history" }))
    expect(await screen.findByText("No bills recorded yet.")).toBeTruthy()
    expect(screen.getByText("Bill no")).toBeTruthy()
  })

  it("retries a failed bill with the same submission key", async () => {
    save.mockRejectedValueOnce(new Error("network")).mockRejectedValueOnce(new Error("network"))
    render(
      <MemoryRouter>
        <AuthProvider>
          <BillingPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    await screen.findByRole("button", { name: "Generate bill" })
    await userEvent.type(screen.getByPlaceholderText("10-digit mobile"), "9876500701")
    await userEvent.type(screen.getByLabelText("Name"), "Anil Kumar")
    await userEvent.click(screen.getByRole("button", { name: "Add" }))
    await userEvent.click(screen.getByRole("button", { name: "Generate bill" }))
    expect(await screen.findByText("The bill could not be saved.")).toBeTruthy()
    await userEvent.click(screen.getByRole("button", { name: "Generate bill" }))
    expect(save).toHaveBeenCalledTimes(2)
    expect(save.mock.calls[0][0].idempotency_key).toBe(save.mock.calls[1][0].idempotency_key)
  })

  it("shows the saved footer note on a new invoice", async () => {
    save.mockResolvedValue({
      id: 9,
      number: "KT/0007",
      date: "2026-12-18",
      customer: "Anil Kumar",
      phone: "9876500701",
      vehicle: "",
      model: "",
      customer_gstin: "",
      email: "",
      email_sent: false,
      payment_mode: "UPI",
      paid_amount: 7670,
      interstate: false,
      service_only: false,
      tally: "Pending",
      taxable: 6500,
      gst: 1170,
      total: 7670,
      discount_percent: 0,
      discount_amount: 0,
      footer_note: "Keep this bill for warranty claims.",
      free_service_value: 0,
      tax: [{ rate: 18, taxable: 6500, gst: 1170, igst: 0, cgst: 585, sgst: 585 }],
      lines: [{ description: "MRF ZLX 185/65 R15", quantity: 1, list_price: 6500, price: 6500, amount: 6500, gst_rate: 18, hsn: "4011 10" }],
      services: [],
      dealer: {
        trade_name: "Keane Tyres",
        legal_name: "Keane Tyres",
        gstin: "32ABCDE1234F1Z5",
        phone: "",
        address: "",
        logo: null,
      },
    })
    render(
      <MemoryRouter>
        <AuthProvider>
          <BillingPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    await screen.findByRole("button", { name: "Generate bill" })
    await userEvent.type(screen.getByPlaceholderText("10-digit mobile"), "9876500701")
    await userEvent.type(screen.getByLabelText("Name"), "Anil Kumar")
    await userEvent.click(screen.getByRole("button", { name: "Add" }))
    await userEvent.click(screen.getByRole("button", { name: "Generate bill" }))
    expect(await screen.findByText(/Keep this bill for warranty claims\./)).toBeTruthy()
    expect(screen.getAllByText("KT/0007").length).toBeGreaterThan(0)
  })
})
