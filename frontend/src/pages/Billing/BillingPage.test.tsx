import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { MemoryRouter } from "react-router"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { AuthProvider } from "../../auth/AuthContext"
import { fetchSession } from "../../services/auth"
import { fetchBilling, fetchBills, fetchCustomerIntelligence, fetchCustomerRecord, fetchPurchaseHistory, lookupCustomer, lookupVehicle, saveBill, searchCustomers } from "../../services/billing"
import type { CustomerIntelligence, CustomerLookup, PurchaseHistory } from "../../types/billing"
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
  searchCustomers: vi.fn(),
  fetchCustomerRecord: vi.fn(),
  fetchPurchaseHistory: vi.fn(),
  fetchCustomerIntelligence: vi.fn(),
  lookupVehicle: vi.fn(),
}))

const session = vi.mocked(fetchSession)
const billing = vi.mocked(fetchBilling)
const bills = vi.mocked(fetchBills)
const lookup = vi.mocked(lookupCustomer)
const save = vi.mocked(saveBill)
const search = vi.mocked(searchCustomers)
const record = vi.mocked(fetchCustomerRecord)
const purchases = vi.mocked(fetchPurchaseHistory)
const intelligence = vi.mocked(fetchCustomerIntelligence)
const vehicleLookup = vi.mocked(lookupVehicle)

const returning: CustomerLookup = {
  id: 4,
  name: "Meera Nair",
  mobile: "9876500801",
  segment: "Private",
  gstin: "",
  email: "",
  vehicles: [{ vehicle_no: "KL 07 CD 1001", model: "i20", size: "185/65 R15", odometer: 42000 }],
  last_bill: null,
  service_visits: 1,
  free_services: 0,
  free_service_value: 0,
  complaints: 0,
  complaint_reason: null,
  complaint_brand: null,
  wants: "",
  usage: "",
}

function historyFixture(bills: PurchaseHistory["bills"]): PurchaseHistory {
  return {
    customer: {
      id: 4,
      name: "Meera Nair",
      mobile: "9876500801",
      segment: "Private",
      gstin: "",
      email: "",
      vehicles: returning.vehicles,
    },
    page: 1,
    page_size: 100,
    total: bills.length,
    bills,
  }
}

const tyreBill: PurchaseHistory["bills"][number] = {
  id: 22,
  number: "KT/0022",
  date: "2026-12-02",
  vehicle_no: "KL 07 CD 1001",
  model: "i20",
  odometer: 42000,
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
      quantity: 2,
      price: 6500,
      amount: 13000,
      gst_rate: 18,
      hsn: "4011",
    },
  ],
  services: [],
}

const serviceBill: PurchaseHistory["bills"][number] = {
  id: 21,
  number: "KT/0021",
  date: "2026-11-01",
  vehicle_no: "KL 07 CD 1001",
  model: "i20",
  odometer: null,
  taxable: 550,
  gst: 99,
  total: 649,
  payment_mode: "Cash",
  paid_amount: 649,
  paid_on: "2026-11-01",
  service_only: true,
  lines: [],
  services: [{ name: "Alignment", quantity: 1, rate: 550, amount: 550, free: false, gst_rate: 18, hsn: "9987" }],
}

function intelligenceFixture(overrides: Partial<CustomerIntelligence> = {}): CustomerIntelligence {
  return {
    customer: { id: 4, name: "Meera Nair", segment: "Private", source_customer_id: null },
    purchase_summary: {
      bill_count: 1,
      tyre_bill_count: 1,
      service_only_bill_count: 0,
      first_bill_date: "2026-12-02",
      latest_bill_date: "2026-12-02",
      tyre_quantity: 2,
    },
    purchase_frequency: { bill_count: 1, span_days: 0 },
    brand_preferences: [{ brand_code: "MRF", brand_name: "MRF", quantity: 2, bill_count: 1 }],
    tyre_sizes: [{ size: "185/65 R15", quantity: 2 }],
    patterns: [{ pattern: "ZLX", quantity: 2 }],
    repeat_purchases: [],
    latest_tyre_purchase: {
      invoice_number: "KT/0022",
      bill_date: "2026-12-02",
      line_id: 44,
      product_id: 7,
      brand_code: "MRF",
      brand_name: "MRF",
      pattern: "ZLX",
      size: "185/65 R15",
      quantity: 2,
    },
    latest_tyre_purchases: [
      {
        invoice_number: "KT/0022",
        bill_date: "2026-12-02",
        line_id: 44,
        product_id: 7,
        brand_code: "MRF",
        brand_name: "MRF",
        pattern: "ZLX",
        size: "185/65 R15",
        quantity: 2,
      },
      {
        invoice_number: "KT/0022",
        bill_date: "2026-12-02",
        line_id: 45,
        product_id: 8,
        brand_code: "APL",
        brand_name: "Apollo",
        pattern: "Amazer",
        size: "185/65 R15",
        quantity: 2,
      },
    ],
    vehicles: [{ vehicle_no: "KL 07 CD 1001", model: "i20", size: "185/65 R15", odometer: 42000 }],
    service_history: [
      { name: "Alignment", service_entries: 1, free_service_entries: 0, paid_service_entries: 1, count_basis: "service_lines" },
    ],
    size_choice: { size: "185/65 R15", source: "selected_size", reason: "Size selected on the current bill takes priority over historical sizes." },
    insights: [
      {
        id: "most-purchased-brand",
        kind: "recorded_purchase",
        text: "Recorded purchase: MRF on 2 tyre(s).",
        evidence: [{ invoice_number: "KT/0022", bill_date: "2026-12-02" }],
      },
    ],
    product_recommendations: [
      {
        product_id: 7,
        brand_code: "MRF",
        brand_name: "MRF",
        pattern: "ZLX",
        size: "185/65 R15",
        selling: 6500,
        stock: 4,
        basis: "previous_product",
        reason: "Previously purchased exact product, matching the chosen size, active and in stock.",
        evidence: [{ invoice_number: "KT/0022", bill_date: "2026-12-02" }],
      },
    ],
    unavailable_preferred_products: [
      {
        product_id: 9,
        brand_code: "BS",
        brand_name: "Bridgestone",
        pattern: "Turanza",
        size: "185/65 R15",
        selling: 7100,
        stock: 0,
        available: false,
        reason: "Out of stock.",
        evidence: [{ invoice_number: "KT/0010", bill_date: "2026-08-01" }],
      },
    ],
    service_recommendations: [
      {
        name: "Alignment",
        charge: "conditional",
        category: "follow_up_eligible",
        basis: "free_service_rule",
        reason: "Alignment may qualify for follow-up eligibility. The final charge is determined by the actual bill.",
        evidence: [{ invoice_number: "KT/0022", bill_date: "2026-12-02", supports: "follow_up_source_tyre_bill" }],
      },
      {
        name: "Balancing",
        charge: "conditional",
        category: "follow_up_eligible",
        basis: "free_service_rule",
        reason: "Balancing may qualify for follow-up eligibility. The final charge is determined by the actual bill.",
        evidence: [{ invoice_number: "KT/0022", bill_date: "2026-12-02", supports: "follow_up_source_tyre_bill" }],
      },
      {
        name: "Rotation",
        charge: "recorded",
        category: "historical",
        basis: "purchase_history",
        reason: "Rotation appears in saved service entries. A historical free or paid entry does not make a future Rotation free.",
        evidence: [{ invoice_number: "KT/0021", bill_date: "2026-11-01" }],
      },
      {
        name: "Nitrogen",
        charge: "conditional",
        category: "billing_determined",
        basis: "bridgestone_rule",
        reason: "Nitrogen is free only if the actual bill includes a tyre whose current catalogue brand code is BS. Billing determines the final charge.",
        evidence: [],
      },
    ],
    ...overrides,
  }
}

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
    search.mockReset()
    record.mockReset()
    purchases.mockReset()
    intelligence.mockReset()
    vehicleLookup.mockReset()
    lookup.mockRejectedValue(new Error("new customer"))
    vehicleLookup.mockRejectedValue(new Error("vehicle is new"))
    purchases.mockResolvedValue(historyFixture([]))
    intelligence.mockResolvedValue(intelligenceFixture())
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
    expect(screen.getByText("Select a customer to see what they bought before.")).toBeTruthy()
    expect(screen.getByText("Select a customer to load purchase insights.")).toBeTruthy()
    await userEvent.click(screen.getByRole("button", { name: "Bill history" }))
    expect(await screen.findByText("No bills recorded yet.")).toBeTruthy()
    expect(screen.getByText("Bill no")).toBeTruthy()
  })

  it("loads purchase history for a searched customer, including several invoices", async () => {
    search.mockResolvedValue({
      items: [{ id: 4, name: "Meera Nair", mobile: "9876500801", segment: "Private", source_customer_id: null, needs_review: false }],
    })
    record.mockResolvedValue(returning)
    purchases.mockResolvedValue(historyFixture([tyreBill, serviceBill]))
    render(
      <MemoryRouter>
        <AuthProvider>
          <BillingPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    await screen.findByRole("button", { name: "Generate bill" })
    await userEvent.type(screen.getByLabelText("Find customer"), "Meera")
    await userEvent.click(await screen.findByRole("button", { name: /Meera Nair/ }))
    expect(await screen.findByText("KT/0022")).toBeTruthy()
    expect(screen.getByText("KT/0021")).toBeTruthy()
    expect(screen.getAllByText(/2 × MRF ZLX 185\/65 R15/).length).toBeGreaterThan(0)
    expect(screen.getAllByText(/Alignment/).length).toBeGreaterThan(0)
    expect(screen.getByText("Previous tyre purchases")).toBeTruthy()
    expect(screen.getByText(/historical records, not AI recommendations/)).toBeTruthy()
    expect(purchases).toHaveBeenCalledWith({ customer_id: 4, page: 1, page_size: 100 })
  })

  it("loads every purchase-history page without repeating an invoice", async () => {
    lookup.mockResolvedValue(returning)
    purchases
      .mockResolvedValueOnce({ ...historyFixture([tyreBill]), total: 2, page_size: 100 })
      .mockResolvedValueOnce({ ...historyFixture([tyreBill, serviceBill]), page: 2, total: 2, page_size: 100 })
    render(
      <MemoryRouter>
        <AuthProvider>
          <BillingPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    await screen.findByRole("button", { name: "Generate bill" })
    await userEvent.type(screen.getByPlaceholderText("10-digit mobile"), "9876500801")
    expect(await screen.findByText("KT/0022")).toBeTruthy()
    expect(screen.getAllByText("KT/0022")).toHaveLength(1)
    expect(screen.getByText("KT/0021")).toBeTruthy()
    expect(purchases).toHaveBeenCalledTimes(2)
    expect(purchases).toHaveBeenNthCalledWith(2, { customer_id: 4, page: 2, page_size: 100 })
  })

  it("shows an empty purchase history and a history error", async () => {
    lookup.mockResolvedValue(returning)
    purchases.mockResolvedValueOnce(historyFixture([]))
    const view = render(
      <MemoryRouter>
        <AuthProvider>
          <BillingPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    await screen.findByRole("button", { name: "Generate bill" })
    await userEvent.type(screen.getByPlaceholderText("10-digit mobile"), "9876500801")
    expect(await screen.findByText("This customer has no purchase history.")).toBeTruthy()
    expect(screen.getByText("No previous tyre or service purchases to show.")).toBeTruthy()
    view.unmount()

    lookup.mockResolvedValue(returning)
    purchases.mockRejectedValueOnce(new Error("history down"))
    render(
      <MemoryRouter>
        <AuthProvider>
          <BillingPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    await screen.findByRole("button", { name: "Generate bill" })
    await userEvent.type(screen.getByPlaceholderText("10-digit mobile"), "9876500801")
    expect(await screen.findByText("Purchase history could not be loaded.")).toBeTruthy()
    expect(screen.getByText("Purchase history could not be loaded, so no historical purchases are shown.")).toBeTruthy()
  })

  it("shows the loading state while purchase history is requested", async () => {
    lookup.mockResolvedValue(returning)
    let release: (value: PurchaseHistory) => void = () => undefined
    purchases.mockReturnValue(new Promise((resolve) => {
      release = resolve
    }))
    render(
      <MemoryRouter>
        <AuthProvider>
          <BillingPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    await screen.findByRole("button", { name: "Generate bill" })
    await userEvent.type(screen.getByPlaceholderText("10-digit mobile"), "9876500801")
    expect(await screen.findAllByText("Loading purchase history…")).toHaveLength(2)
    release(historyFixture([tyreBill]))
    expect(await screen.findByText("KT/0022")).toBeTruthy()
  })

  it("keeps existing price, GST, and payment totals on the bill", async () => {
    render(
      <MemoryRouter>
        <AuthProvider>
          <BillingPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    await screen.findByRole("button", { name: "Generate bill" })
    await userEvent.click(screen.getByRole("button", { name: "Add" }))
    expect(screen.getByText("Tyres (4)")).toBeTruthy()
    expect(screen.getByText("GST 18% (CGST 9% + SGST 9%)")).toBeTruthy()
    expect(screen.getAllByText("₹30,680").length).toBeGreaterThan(0)
    await userEvent.click(screen.getByRole("button", { name: "Card" }))
    expect(screen.getByText("Bill total · paid by Card")).toBeTruthy()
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

  it("does not save a selected customer after the name is cleared", async () => {
    lookup.mockResolvedValue(returning)
    purchases.mockResolvedValue(historyFixture([]))
    render(
      <MemoryRouter>
        <AuthProvider>
          <BillingPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    await screen.findByRole("button", { name: "Generate bill" })
    await userEvent.type(screen.getByPlaceholderText("10-digit mobile"), "9876500801")
    expect(await screen.findByText("Returning customer")).toBeTruthy()
    await userEvent.clear(screen.getByLabelText("Name"))
    await userEvent.click(screen.getByRole("button", { name: "Add" }))
    await userEvent.click(screen.getByRole("button", { name: "Generate bill" }))
    expect(await screen.findByText("Enter the customer name.")).toBeTruthy()
    expect(save).not.toHaveBeenCalled()
  })

  it("still saves a walk-in bill when the name is left blank", async () => {
    save.mockResolvedValue({
      id: 11,
      number: "KT/0011",
      date: "2026-12-21",
      customer: "Walk-in customer",
      phone: "9876500799",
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
      footer_note: "",
      free_service_value: 0,
      tax: [{ rate: 18, taxable: 6500, gst: 1170, igst: 0, cgst: 585, sgst: 585 }],
      lines: [{ description: "MRF ZLX 185/65 R15", quantity: 1, list_price: 6500, price: 6500, amount: 6500, gst_rate: 18, hsn: "4011 10" }],
      services: [],
      dealer: { trade_name: "Keane Tyres", legal_name: "Keane Tyres", gstin: "32ABCDE1234F1Z5", phone: "", address: "", logo: null },
    })
    render(
      <MemoryRouter>
        <AuthProvider>
          <BillingPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    await screen.findByRole("button", { name: "Generate bill" })
    await userEvent.type(screen.getByPlaceholderText("10-digit mobile"), "9876500799")
    await userEvent.click(screen.getByRole("button", { name: "Add" }))
    await userEvent.click(screen.getByRole("button", { name: "Generate bill" }))
    expect(save).toHaveBeenCalled()
    expect(save.mock.calls[0][0].name).toBe("")
    expect(await screen.findByText("Walk-in customer")).toBeTruthy()
  })

  it("shows a follow-up alignment as free after a recent four-tyre purchase", async () => {
    lookup.mockResolvedValue(returning)
    const today = new Date().toISOString().slice(0, 10)
    purchases.mockResolvedValue(
      historyFixture([
        {
          ...tyreBill,
          date: today,
          lines: [{ ...tyreBill.lines[0], quantity: 4, amount: 26000 }],
          services: [{ name: "Alignment", quantity: 1, rate: 550, amount: 0, free: true, free_reason: "With 4 tyres", gst_rate: 18, hsn: "9987" }],
        },
      ]),
    )
    render(
      <MemoryRouter>
        <AuthProvider>
          <BillingPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    await screen.findByRole("button", { name: "Generate bill" })
    await userEvent.type(screen.getByPlaceholderText("10-digit mobile"), "9876500801")
    expect(await screen.findByText("Returning customer")).toBeTruthy()
    await userEvent.click(screen.getByRole("button", { name: "Service bill" }))
    await userEvent.click(screen.getByRole("button", { name: "+ Alignment" }))
    expect(await screen.findByText(/Alignment FREE/)).toBeTruthy()
    expect(screen.getAllByText("₹0").length).toBeGreaterThan(0)
  })

  it("charges alignment on a service bill when there is no recent tyre purchase", async () => {
    lookup.mockResolvedValue(returning)
    purchases.mockResolvedValue(historyFixture([]))
    render(
      <MemoryRouter>
        <AuthProvider>
          <BillingPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    await screen.findByRole("button", { name: "Generate bill" })
    await userEvent.type(screen.getByPlaceholderText("10-digit mobile"), "9876500801")
    expect(await screen.findByText("Returning customer")).toBeTruthy()
    await userEvent.click(screen.getByRole("button", { name: "Service bill" }))
    await userEvent.click(screen.getByRole("button", { name: "+ Alignment" }))
    expect((await screen.findAllByText("₹649")).length).toBeGreaterThan(0)
  })

  it("finds a customer from a 10-digit mobile and keeps an exact id match first", async () => {
    search.mockImplementation(async (query: string) => {
      if (query === "6100000075") {
        return { items: [{ id: 20, name: "Chitra Nair SYN0075", mobile: "6100000075", segment: "Private", source_customer_id: "SYN0075", needs_review: false }] }
      }
      if (query === "20") {
        return {
          items: [
            { id: 20, name: "Chitra Nair SYN0075", mobile: "6100000075", segment: "Private", source_customer_id: "SYN0075", needs_review: false },
            { id: 244, name: "Asha Sethi SYN0121", mobile: "6100000121", segment: "Private", source_customer_id: "SYN0121", needs_review: false },
          ],
        }
      }
      return { items: [] }
    })
    render(
      <MemoryRouter>
        <AuthProvider>
          <BillingPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    await screen.findByRole("button", { name: "Generate bill" })
    await userEvent.type(screen.getByLabelText("Find customer"), "6100000075")
    expect(await screen.findByRole("button", { name: /Chitra Nair SYN0075/ })).toBeTruthy()
    expect(search).toHaveBeenCalledWith("6100000075")
    await userEvent.clear(screen.getByLabelText("Find customer"))
    await userEvent.type(screen.getByLabelText("Find customer"), "20")
    const matches = await screen.findAllByRole("button", { name: /SYN0075|SYN0121/ })
    expect(matches[0].textContent).toContain("Chitra Nair SYN0075")
    expect(matches[1].textContent).toContain("Asha Sethi SYN0121")
  })

  it("requests intelligence for the selected customer with size and vehicle", async () => {
    lookup.mockResolvedValue(returning)
    render(
      <MemoryRouter>
        <AuthProvider>
          <BillingPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    await screen.findByRole("button", { name: "Generate bill" })
    await userEvent.type(screen.getByPlaceholderText("10-digit mobile"), "9876500801")
    expect(await screen.findByText("Recorded purchase: MRF on 2 tyre(s).")).toBeTruthy()
    expect(intelligence).toHaveBeenCalledWith(4, { size: "185/65 R15", vehicle_no: "KL 07 CD 1001" })
  })

  it("refreshes intelligence when the customer, vehicle, or size changes", async () => {
    const other: CustomerLookup = {
      ...returning,
      id: 8,
      name: "Arun Das",
      mobile: "9876500802",
      vehicles: [
        { vehicle_no: "KL 07 CD 1001", model: "i20", size: "185/65 R15", odometer: 42000 },
        { vehicle_no: "KL 07 CD 2002", model: "City", size: "195/55 R16", odometer: 12000 },
      ],
    }
    lookup.mockImplementation(async (phone: string) => (phone === "9876500802" ? other : returning))
    const board = await billing()
    billing.mockResolvedValue({
      ...board,
      sizes: ["185/65 R15", "195/55 R16"],
    })
    render(
      <MemoryRouter>
        <AuthProvider>
          <BillingPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    await screen.findByRole("button", { name: "Generate bill" })
    await userEvent.type(screen.getByPlaceholderText("10-digit mobile"), "9876500801")
    await screen.findByText("Returning customer")
    const callsAfterFirst = intelligence.mock.calls.length
    await userEvent.selectOptions(screen.getByLabelText("Tyre size"), "195/55 R16")
    expect(intelligence.mock.calls.length).toBeGreaterThan(callsAfterFirst)
    expect(intelligence).toHaveBeenLastCalledWith(4, { size: "195/55 R16", vehicle_no: "KL 07 CD 1001" })

    await userEvent.clear(screen.getByPlaceholderText("10-digit mobile"))
    await userEvent.type(screen.getByPlaceholderText("10-digit mobile"), "9876500802")
    expect(await screen.findByText("Arun Das · 9876500802 · details filled from the saved customer record")).toBeTruthy()
    expect(intelligence).toHaveBeenLastCalledWith(8, { size: "185/65 R15", vehicle_no: "KL 07 CD 1001" })
    await userEvent.click(screen.getByRole("button", { name: "KL 07 CD 2002" }))
    await waitFor(() => {
      expect(intelligence).toHaveBeenLastCalledWith(8, { size: "195/55 R16", vehicle_no: "KL 07 CD 2002" })
    })
  })

  it("debounces intelligence requests while a vehicle registration is typed", async () => {
    lookup.mockResolvedValue(returning)
    render(
      <MemoryRouter>
        <AuthProvider>
          <BillingPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    await screen.findByRole("button", { name: "Generate bill" })
    await userEvent.type(screen.getByPlaceholderText("10-digit mobile"), "9876500801")
    expect(await screen.findByText("Returning customer")).toBeTruthy()
    const callsBeforeTyping = intelligence.mock.calls.length
    await userEvent.clear(screen.getByLabelText("Vehicle no."))
    await userEvent.type(screen.getByLabelText("Vehicle no."), "KL07ZZ9999")
    expect(intelligence.mock.calls.length).toBe(callsBeforeTyping)
    await waitFor(() => {
      expect(intelligence).toHaveBeenLastCalledWith(4, { size: "185/65 R15", vehicle_no: "KL07ZZ9999" })
    })
    expect(intelligence.mock.calls.length).toBe(callsBeforeTyping + 1)
  })

  it("does not request intelligence for an incomplete vehicle registration", async () => {
    lookup.mockResolvedValue(returning)
    render(
      <MemoryRouter>
        <AuthProvider>
          <BillingPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    await screen.findByRole("button", { name: "Generate bill" })
    await userEvent.type(screen.getByPlaceholderText("10-digit mobile"), "9876500801")
    expect(await screen.findByText("Returning customer")).toBeTruthy()
    const callsBeforeTyping = intelligence.mock.calls.length
    await userEvent.clear(screen.getByLabelText("Vehicle no."))
    await userEvent.type(screen.getByLabelText("Vehicle no."), "KL07")
    await new Promise((resolve) => window.setTimeout(resolve, 800))
    expect(intelligence.mock.calls.length).toBe(callsBeforeTyping)
    expect(intelligence.mock.calls.some((call) => call[1]?.vehicle_no === "KL07")).toBe(false)
  })

  it("refreshes intelligence immediately when the selected customer changes", async () => {
    const other: CustomerLookup = { ...returning, id: 8, name: "Arun Das", mobile: "9876500802" }
    lookup.mockImplementation(async (phone: string) => (phone === "9876500802" ? other : returning))
    render(
      <MemoryRouter>
        <AuthProvider>
          <BillingPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    await screen.findByRole("button", { name: "Generate bill" })
    await userEvent.type(screen.getByPlaceholderText("10-digit mobile"), "9876500801")
    expect(await screen.findByText("Returning customer")).toBeTruthy()
    await userEvent.clear(screen.getByPlaceholderText("10-digit mobile"))
    await userEvent.type(screen.getByPlaceholderText("10-digit mobile"), "9876500802")
    expect(await screen.findByText("Arun Das · 9876500802 · details filled from the saved customer record")).toBeTruthy()
    expect(intelligence).toHaveBeenLastCalledWith(8, { size: "185/65 R15", vehicle_no: "KL 07 CD 1001" })
  })

  it("ignores a stale intelligence response after the vehicle changes", async () => {
    lookup.mockResolvedValue(returning)
    let releaseFirst: (value: CustomerIntelligence) => void = () => undefined
    intelligence.mockImplementation((_customerId: number, params?: { vehicle_no?: string }) => {
      if (params?.vehicle_no === "KL07ZZ9999") {
        return Promise.resolve(
          intelligenceFixture({
            insights: [{ id: "vehicle", kind: "recorded_purchase", text: "Recorded purchase: Apollo on 2 tyre(s).", evidence: [] }],
          }),
        )
      }
      return new Promise((resolve) => {
        releaseFirst = resolve
      })
    })
    render(
      <MemoryRouter>
        <AuthProvider>
          <BillingPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    await screen.findByRole("button", { name: "Generate bill" })
    await userEvent.type(screen.getByPlaceholderText("10-digit mobile"), "9876500801")
    expect(await screen.findByText("Loading customer intelligence…")).toBeTruthy()
    await userEvent.clear(screen.getByLabelText("Vehicle no."))
    await userEvent.type(screen.getByLabelText("Vehicle no."), "KL07ZZ9999")
    expect(await screen.findByText("Recorded purchase: Apollo on 2 tyre(s).")).toBeTruthy()
    releaseFirst(intelligenceFixture())
    expect(screen.queryByText("Recorded purchase: MRF on 2 tyre(s).")).toBeNull()
    expect(screen.getByText("Recorded purchase: Apollo on 2 tyre(s).")).toBeTruthy()
  })

  it("ignores a stale intelligence response from the previous customer", async () => {
    const other: CustomerLookup = { ...returning, id: 8, name: "Arun Das", mobile: "9876500802" }
    lookup.mockImplementation(async (phone: string) => (phone === "9876500802" ? other : returning))
    let releaseFirst: (value: CustomerIntelligence) => void = () => undefined
    intelligence.mockImplementation((customerId: number) => {
      if (customerId === 4) {
        return new Promise((resolve) => {
          releaseFirst = resolve
        })
      }
      return Promise.resolve(
        intelligenceFixture({
          customer: { id: 8, name: "Arun Das", segment: "Private", source_customer_id: null },
          insights: [{ id: "current", kind: "recorded_purchase", text: "Recorded purchase: Apollo on 2 tyre(s).", evidence: [] }],
        }),
      )
    })
    render(
      <MemoryRouter>
        <AuthProvider>
          <BillingPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    await screen.findByRole("button", { name: "Generate bill" })
    await userEvent.type(screen.getByPlaceholderText("10-digit mobile"), "9876500801")
    expect(await screen.findByText("Loading customer intelligence…")).toBeTruthy()
    await userEvent.clear(screen.getByPlaceholderText("10-digit mobile"))
    await userEvent.type(screen.getByPlaceholderText("10-digit mobile"), "9876500802")
    expect(await screen.findByText("Recorded purchase: Apollo on 2 tyre(s).")).toBeTruthy()
    releaseFirst(intelligenceFixture())
    expect(screen.queryByText("Recorded purchase: MRF on 2 tyre(s).")).toBeNull()
    expect(screen.getByText("Recorded purchase: Apollo on 2 tyre(s).")).toBeTruthy()
  })

  it("renders intelligence insights, latest lines, prices, stock, and unavailable products", async () => {
    lookup.mockResolvedValue(returning)
    render(
      <MemoryRouter>
        <AuthProvider>
          <BillingPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    await screen.findByRole("button", { name: "Generate bill" })
    await userEvent.type(screen.getByPlaceholderText("10-digit mobile"), "9876500801")
    expect(await screen.findByText("Recorded purchase: MRF on 2 tyre(s).")).toBeTruthy()
    expect(screen.getAllByText(/KT\/0022/).length).toBeGreaterThan(0)
    expect(screen.getByText(/2 × Apollo Amazer 185\/65 R15/)).toBeTruthy()
    expect(screen.getByText(/₹6,500 · 4 visible · Purchase history/)).toBeTruthy()
    expect(screen.getByText("Unavailable preferred products")).toBeTruthy()
    expect(screen.getByText(/Unavailable · Bridgestone Turanza 185\/65 R15/)).toBeTruthy()
    expect(screen.getByText("Product recommendations")).toBeTruthy()
  })

  it("shows conditional and recorded service states without calling them free", async () => {
    lookup.mockResolvedValue(returning)
    render(
      <MemoryRouter>
        <AuthProvider>
          <BillingPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    await screen.findByRole("button", { name: "Generate bill" })
    await userEvent.type(screen.getByPlaceholderText("10-digit mobile"), "9876500801")
    expect(await screen.findByText(/Nitrogen is free only if the actual bill/)).toBeTruthy()
    const nitrogen = screen.getByText(/Nitrogen is free only if the actual bill/).closest("li")
    const alignment = screen.getByText(/Alignment may qualify/).closest("li")
    const balancing = screen.getByText(/Balancing may qualify/).closest("li")
    const rotation = screen.getByText(/Rotation appears in saved service entries/).closest("li")
    expect(nitrogen?.textContent).toContain("Conditional")
    expect(nitrogen?.textContent).not.toContain("FREE")
    expect(alignment?.textContent).toContain("Conditional")
    expect(alignment?.textContent).not.toContain("FREE")
    expect(balancing?.textContent).toContain("Conditional")
    expect(balancing?.textContent).not.toContain("FREE")
    expect(rotation?.textContent).toContain("Recorded history")
    expect(rotation?.textContent).toContain("historical")
    expect(screen.getByText(/Final service charges are determined during billing/)).toBeTruthy()
  })

  it("explains a missing size without inventing product recommendations", async () => {
    lookup.mockResolvedValue(returning)
    intelligence.mockResolvedValue(
      intelligenceFixture({
        size_choice: {
          size: null,
          source: "none",
          reason: "No size or vehicle was selected, and the recorded vehicles or purchases use more than one tyre size. Select a vehicle or size.",
        },
        product_recommendations: [],
      }),
    )
    render(
      <MemoryRouter>
        <AuthProvider>
          <BillingPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    await screen.findByRole("button", { name: "Generate bill" })
    await userEvent.type(screen.getByPlaceholderText("10-digit mobile"), "9876500801")
    expect(await screen.findByText(/use more than one tyre size. Select a vehicle or size/)).toBeTruthy()
    expect(screen.getByText("No product recommendations are shown until a vehicle or size is selected.")).toBeTruthy()
    expect(screen.queryByText("Previously purchased exact product, matching the chosen size, active and in stock.")).toBeNull()
    expect(screen.getByText("Recorded purchase: MRF on 2 tyre(s).")).toBeTruthy()
  })

  it("keeps billing usable when intelligence fails", async () => {
    lookup.mockResolvedValue(returning)
    intelligence.mockRejectedValue(new Error("intelligence down"))
    save.mockResolvedValue({
      id: 12,
      number: "KT/0012",
      date: "2026-12-21",
      customer: "Meera Nair",
      phone: "9876500801",
      vehicle: "KL 07 CD 1001",
      model: "i20",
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
      footer_note: "",
      free_service_value: 0,
      tax: [{ rate: 18, taxable: 6500, gst: 1170, igst: 0, cgst: 585, sgst: 585 }],
      lines: [{ description: "MRF ZLX 185/65 R15", quantity: 1, list_price: 6500, price: 6500, amount: 6500, gst_rate: 18, hsn: "4011 10" }],
      services: [],
      dealer: { trade_name: "Keane Tyres", legal_name: "Keane Tyres", gstin: "32ABCDE1234F1Z5", phone: "", address: "", logo: null },
    })
    render(
      <MemoryRouter>
        <AuthProvider>
          <BillingPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    await screen.findByRole("button", { name: "Generate bill" })
    await userEvent.type(screen.getByPlaceholderText("10-digit mobile"), "9876500801")
    expect(await screen.findByText(/Billing can still continue/)).toBeTruthy()
    expect(screen.getByRole("button", { name: "Retry intelligence" })).toBeTruthy()
    await userEvent.click(screen.getByRole("button", { name: "Add" }))
    await userEvent.click(screen.getByRole("button", { name: "Generate bill" }))
    expect(save).toHaveBeenCalled()
    expect((await screen.findAllByText("KT/0012")).length).toBeGreaterThan(0)
  })
})
