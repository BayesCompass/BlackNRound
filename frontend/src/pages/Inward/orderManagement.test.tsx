import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { MemoryRouter } from "react-router"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { fetchInward } from "../../services/inward"
import { createSalesOrder, emailSalesOrder, fetchOrders } from "../../services/orders"
import type { InwardBoard } from "../../types/inward"
import { InwardPage } from "./InwardPage"

vi.mock("../../services/inward", () => ({
  fetchInward: vi.fn(),
  postInvoice: vi.fn(),
  recordPayment: vi.fn(),
  recordCreditNote: vi.fn(),
  addExpense: vi.fn(),
}))

vi.mock("../../services/orders", () => ({
  fetchOrders: vi.fn(),
  createPurchaseOrder: vi.fn(),
  changePurchaseStatus: vi.fn(),
  payPurchaseOrder: vi.fn(),
  receivePurchaseOrder: vi.fn(),
  createSalesOrder: vi.fn(),
  searchOrderCustomers: vi.fn(),
  changeSalesStatus: vi.fn(),
  paySalesOrder: vi.fn(),
  emailSalesOrder: vi.fn(),
  billSalesOrder: vi.fn(),
}))

const load = vi.mocked(fetchInward)
const orders = vi.mocked(fetchOrders)
const create = vi.mocked(createSalesOrder)
const mail = vi.mocked(emailSalesOrder)

function board(): InwardBoard {
  return {
    invoices: [],
    kpis: {
      open_balance: 0,
      open_count: 0,
      overdue_balance: 0,
      overdue_count: 0,
      due_soon_balance: 0,
      due_soon_count: 0,
      cash_discount: 0,
      cash_discount_count: 0,
    },
    credit_notes: [{
      id: 1,
      supplier_name: "MRF Depot",
      brand_name: "MRF",
      reference: "CN-1",
      reason: "Cash discount",
      against: "—",
      taxable: 100,
      gst: 0,
      amount: 100,
      adjustment: "On account",
      note_date: "2026-12-01",
    }],
    expected: [],
    expected_late: 0,
    kept_on_account: 100,
    suppliers: [{ id: 1, name: "MRF Depot", gstin: "32ABCDE1234F1Z5", credit_days: 30, brands: ["MRF"] }],
    locations: [{ id: 4, name: "Shop", location_type: "store" }],
    products: [{ id: 9, brand_code: "MRF", brand_name: "MRF", size: "185/65 R15", pattern: "ZLX", invoice: 5000, trade_percent: 10, gst_rate: 18 }],
    reasons: [{ group: "Price", items: [{ name: "Rate difference", with_gst: true }] }],
    expense_heads: ["Staff tea & food"],
    home_gstin: "32AAAAA0000A1Z5",
  }
}

describe("Inward parity and orders", () => {
  beforeEach(() => {
    load.mockReset()
    orders.mockReset()
    create.mockReset()
    mail.mockReset()
    load.mockResolvedValue(board())
    orders.mockResolvedValue({
      purchase_orders: [],
      sales_orders: [],
      email_configured: false,
      products: [{ id: 9, brand_code: "MRF", brand_name: "MRF", size: "185/65 R15", pattern: "ZLX", invoice: 5000, selling: 6500, stock: 0 }],
      suppliers: [{ id: 1, name: "MRF Depot", gstin: "32ABCDE1234F1Z5", phone: "", email: "", credit_days: 30, brands: ["MRF"] }],
    })
  })

  it("shows received-by-reason answers and the original credit-note sentence", async () => {
    const user = userEvent.setup()
    render(
      <MemoryRouter>
        <InwardPage />
      </MemoryRouter>,
    )
    await user.click(await screen.findByRole("button", { name: "Credit notes" }))
    expect(screen.getByText(/cash discounts, scheme payouts, price drops, rate differences, claims/)).toBeTruthy()
    expect(screen.getByText("Received by reason")).toBeTruthy()
    expect(screen.getByText(/How much do brands still owe us/)).toBeTruthy()
    expect(screen.getByText(/Which brand is slowest/)).toBeTruthy()
    expect(screen.getByText(/Is credit sitting unused/)).toBeTruthy()
  })

  it("keeps Send Mail beside Add Order and does not claim an unconfigured send", async () => {
    const user = userEvent.setup()
    create.mockResolvedValue({
      order: {
        id: 3,
        number: "SO-2026-00001",
        customer_name: "Anil",
        phone: "9876500801",
        email: "anil@example.com",
        company_name: "",
        customer_details: "",
        ordered_at: "2026-12-18T10:00:00Z",
        fulfil_at: null,
        status: "Order Placed",
        notes: "",
        discount_percent: 0,
        taxable: 6500,
        gst: 1170,
        total: 7670,
        paid: 0,
        outstanding: 7670,
        sales_bill_id: null,
        bill_number: null,
        email_status: "",
        email_sent_at: null,
        email_error: "",
        lines: [],
        payments: [],
        history: [],
      },
    })
    mail.mockResolvedValue({ order: create.mock.results[0] as never, attempt: { status: "unconfigured", error: "Email sending is not configured." } })
    render(
      <MemoryRouter>
        <InwardPage />
      </MemoryRouter>,
    )
    await user.click(await screen.findByRole("button", { name: "Order management" }))
    expect((await screen.findAllByText("Email sending is not configured.")).length).toBeGreaterThan(0)
    expect(screen.getByRole("button", { name: "Add Order" })).toBeTruthy()
    expect(screen.getByRole("button", { name: "Send Mail" })).toBeTruthy()
    await user.type(screen.getByLabelText("Customer name"), "Anil")
    await user.type(screen.getByLabelText("Phone"), "9876500801")
    await user.type(screen.getByLabelText("Email"), "anil@example.com")
    await user.click(screen.getByRole("button", { name: "Send Mail" }))
    expect(create).toHaveBeenCalled()
    expect(mail).toHaveBeenCalled()
    expect((await screen.findAllByText("Email sending is not configured.")).length).toBeGreaterThan(0)
    expect(screen.queryByText(/confirmation sent/i)).toBeNull()
  })
})
