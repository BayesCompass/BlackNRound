import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { MemoryRouter } from "react-router"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { fetchInward, postInvoice } from "../../services/inward"
import type { InwardBoard } from "../../types/inward"
import { InwardPage } from "./InwardPage"
import { FILE_NOTICE, filterInvoices, invoiceStatus, lineCheck, lineTaxable, taxRows } from "./inwardView"

vi.mock("../../services/inward", () => ({
  fetchInward: vi.fn(),
  postInvoice: vi.fn(),
  recordPayment: vi.fn(),
  recordCreditNote: vi.fn(),
  addExpense: vi.fn(),
}))

const load = vi.mocked(fetchInward)
const post = vi.mocked(postInvoice)

function board(partial: Partial<InwardBoard> = {}): InwardBoard {
  return {
    invoices: [],
    kpis: {
      open_balance: 10620,
      open_count: 1,
      overdue_balance: 0,
      overdue_count: 0,
      due_soon_balance: 10620,
      due_soon_count: 1,
      cash_discount: 0,
      cash_discount_count: 1,
    },
    credit_notes: [],
    expected: [],
    expected_late: 0,
    kept_on_account: 0,
    suppliers: [{ id: 1, name: "MRF Depot", gstin: "32ABCDE1234F1Z5", credit_days: 30, brands: ["MRF"] }],
    locations: [{ id: 4, name: "Shop", location_type: "store" }],
    products: [{ id: 9, brand_code: "MRF", brand_name: "MRF", size: "185/65 R15", pattern: "ZLX", invoice: 5000, trade_percent: 10, gst_rate: 18 }],
    reasons: [{ group: "Price", items: [{ name: "Rate difference", with_gst: true }] }],
    expense_heads: ["Staff tea & food"],
    home_gstin: "32AAAAA0000A1Z5",
    ...partial,
  }
}

describe("inward calculations", () => {
  it("marks paid, overdue, and due the way the reference does", () => {
    expect(invoiceStatus(1000, 1000, "2026-01-01", "2026-12-16")).toBe("Paid")
    expect(invoiceStatus(999, 1000, "2026-01-01", "2026-12-16")).toBe("Paid")
    expect(invoiceStatus(0, 1000, "2026-12-01", "2026-12-16")).toBe("Overdue")
    expect(invoiceStatus(0, 1000, "2026-12-20", "2026-12-16")).toBe("Due")
  })

  it("sorts open invoices by due date and caps the list at 50", () => {
    const invoices = Array.from({ length: 3 }, (_, index) => ({
      id: index + 1,
      supplier_id: 1,
      supplier_name: "Depot",
      brand_code: "MRF",
      brand_name: "MRF",
      brand_color: "#579bfc",
      invoice_number: `N${index}`,
      invoice_date: "2026-12-01",
      due_date: index === 0 ? "2026-12-20" : "2026-12-10",
      location_name: "Shop",
      quantity: 1,
      taxable: 1,
      gst: 1,
      total: 2,
      paid: index === 2 ? 2 : 0,
      balance: index === 2 ? 0 : 2,
      paid_on: null,
      status: index === 2 ? "Paid" as const : "Due" as const,
      cash_discount_percent: 0,
      interstate: false,
      prompt_save: 0,
    }))
    const open = filterInvoices(invoices, "open")
    expect(open.map((row) => row.id)).toEqual([2, 1])
    const many = Array.from({ length: 60 }, (_, index) => ({ ...invoices[0], id: index + 1, status: "Due" as const, due_date: "2026-12-01" }))
    expect(filterInvoices(many, "all")).toHaveLength(50)
  })

  it("prices a line after trade and rounds GST by rate", () => {
    expect(lineTaxable(2, 5000, 10)).toBe(9000)
    expect(taxRows([{ rate: 18, taxable: 9000 }])).toEqual([{ rate: 18, taxable: 9000, gst: 1620 }])
    expect(lineCheck(board().products[0], 5200).tone).toBe("amber")
    expect(lineCheck(undefined, 5000).label).toBe("Map to a SKU")
  })
})

describe("Inward page", () => {
  beforeEach(() => {
    load.mockReset()
    post.mockReset()
    load.mockResolvedValue(board())
  })

  it("shows the open balance and does not offer a sample invoice", async () => {
    const user = userEvent.setup()
    render(
      <MemoryRouter>
        <InwardPage />
      </MemoryRouter>,
    )
    expect(await screen.findByText("Open balance")).toBeTruthy()
    expect(screen.getAllByText("₹10,620").length).toBeGreaterThan(0)
    await user.click(screen.getByRole("button", { name: "New inward" }))
    expect(screen.queryByRole("button", { name: "Use sample invoice" })).toBeNull()
    await user.click(screen.getByRole("button", { name: "Enter invoice" }))
    expect((screen.getByRole("button", { name: "Post inward" }) as HTMLButtonElement).disabled).toBe(true)
    await user.selectOptions(screen.getByLabelText("Our SKU"), "9")
    expect((screen.getByRole("button", { name: "Post inward" }) as HTMLButtonElement).disabled).toBe(false)
  })

  it("does not pretend a file was read into sample lines", async () => {
    const user = userEvent.setup()
    render(
      <MemoryRouter>
        <InwardPage />
      </MemoryRouter>,
    )
    await user.click(await screen.findByRole("button", { name: "New inward" }))
    const input = document.querySelector("input[type=file]") as HTMLInputElement
    const file = new File(["not-an-invoice"], "bill.pdf", { type: "application/pdf" })
    await user.upload(input, file)
    expect(await screen.findByText(FILE_NOTICE)).toBeTruthy()
    expect(screen.queryByDisplayValue("MRF/KCH/88214")).toBeNull()
  })
})
