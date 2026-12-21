import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { MemoryRouter } from "react-router"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { AuthProvider } from "../../auth/AuthContext"
import { fetchSession } from "../../services/auth"
import { fetchGstSummary, saveGstSummary } from "../../services/accounts"
import type { SessionUser } from "../../types/auth"
import type { GstSummary } from "../../types/accounts"
import { AccountsPage } from "./AccountsPage"

vi.mock("../../services/auth", () => ({
  fetchBootstrapStatus: vi.fn(),
  bootstrapOwner: vi.fn(),
  fetchSession: vi.fn(),
  signIn: vi.fn(),
  signOut: vi.fn(),
  changePassword: vi.fn(),
}))

vi.mock("../../services/accounts", () => ({
  fetchGstSummary: vi.fn(),
  saveGstSummary: vi.fn(),
}))

const session = vi.mocked(fetchSession)
const summary = vi.mocked(fetchGstSummary)
const save = vi.mocked(saveGstSummary)

const owner: SessionUser = {
  id: 1,
  name: "Zidane Rahman",
  mobile: "9000000011",
  role: "owner",
  all_locations: true,
  location_ids: [],
  discount_cap: "15.00",
  must_change_password: false,
  modules: ["dashboard", "accounts", "settings"],
  actions: ["business"],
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

const empty: GstSummary = {
  filing: "Monthly",
  ca_name: "",
  ca_email: "",
  periods: [{ key: "m0", name: "December 2026", open: true }],
  period: { key: "m0", name: "December 2026", open: true, from: "2026-12-01", to: "2026-12-21" },
  gstr1: {
    due_label: "11 Jan 27",
    when: "in 21 days",
    overdue: false,
    b2b_count: 0,
    b2b_taxable: "0.00",
    b2b_gst: "0.00",
    b2c_count: 0,
    b2c_taxable: "0.00",
    b2c_gst: "0.00",
    hsn_count: 0,
    bills_used: 0,
    cancelled: 0,
    taxable: "0.00",
    gst: "0.00",
  },
  gstr3b: {
    due_label: "20 Jan 27",
    when: "in 30 days",
    overdue: false,
    collected: "0.00",
    purchases: "0.00",
    net: "0.00",
    credit: false,
    cgst: "0.00",
    sgst: "0.00",
    igst: "0.00",
    pmt_paid: null,
    balance: null,
  },
  pmt06: [],
  b2b: [],
  b2b_count: 0,
  b2c: [],
  b2c_count: 0,
  series: [],
  hsn: [],
  itc: [],
  itc_totals: { count: 0, taxable: "0.00", gst: "0.00" },
  itc_breakdown: {
    eligible_purchase_gst: "0.00",
    non_claimable_gst: "0.00",
    credit_note_reversals: "0.00",
    net_claimable_itc: "0.00",
    warnings: [],
  },
  credit_notes: [],
  net: {
    collected_cgst: "0.00",
    collected_sgst: "0.00",
    collected_igst: "0.00",
    collected: "0.00",
    purchase_cgst: "0.00",
    purchase_sgst: "0.00",
    purchase_igst: "0.00",
    purchases: "0.00",
    payable_cgst: "0.00",
    payable_sgst: "0.00",
    payable_igst: "0.00",
    payable: "0.00",
  },
}

describe("Accounts GST", () => {
  beforeEach(() => {
    session.mockReset()
    summary.mockReset()
    save.mockReset()
    session.mockResolvedValue(owner)
    summary.mockResolvedValue(empty)
  })

  it("opens on the GST tab and shows the empty summary", async () => {
    render(
      <MemoryRouter>
        <AuthProvider>
          <AccountsPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByRole("button", { name: "GST" })).toBeTruthy()
    expect(screen.getByText("GSTR-1")).toBeTruthy()
    expect(screen.getByText("GSTR-3B")).toBeTruthy()
    expect(screen.getByText("Business sales (B2B)")).toBeTruthy()
    expect(screen.getAllByText("None in this period.").length).toBeGreaterThan(0)
    expect(screen.getByText("Eligible purchase ITC")).toBeTruthy()
    expect(screen.getByText("Non-claimable purchase GST")).toBeTruthy()
    expect(screen.getByText("Supplier credit-note ITC reversals")).toBeTruthy()
    expect(screen.getByText("Net claimable ITC")).toBeTruthy()
    await userEvent.click(screen.getByRole("button", { name: "Tally Export" }))
    expect(screen.getByText("Tally Export is Phase 2.")).toBeTruthy()
  })

  it("shows the ITC breakdown and reconciles it to GSTR-3B", async () => {
    summary.mockResolvedValue({
      ...empty,
      gstr3b: { ...empty.gstr3b, collected: "900.00", purchases: "540.00", net: "360.00" },
      itc: [
        {
          supplier: "GST Depot",
          gstin: "32ABCDE1234F1Z5",
          gstin_missing: false,
          claimable: true,
          count: 1,
          taxable: "4000.00",
          gst: "720.00",
        },
        {
          supplier: "GST Missing",
          gstin: "",
          gstin_missing: true,
          claimable: false,
          count: 1,
          taxable: "1000.00",
          gst: "180.00",
        },
      ],
      itc_totals: { count: 1, taxable: "3000.00", gst: "540.00" },
      itc_breakdown: {
        eligible_purchase_gst: "720.00",
        non_claimable_gst: "180.00",
        credit_note_reversals: "180.00",
        net_claimable_itc: "540.00",
        warnings: ["Credit note CN-U could not be split into CGST, SGST, or IGST."],
      },
      credit_notes: [
        {
          id: 4,
          supplier: "GST Depot",
          reference: "CN-1",
          reason: "Goods returned",
          note_date: "2026-12-10",
          taxable: "1000.00",
          gst: "180.00",
          reversed: true,
          detail: "Reversed from claimable ITC",
        },
      ],
      net: { ...empty.net, collected: "900.00", purchases: "540.00", payable: "360.00" },
    })
    render(
      <MemoryRouter>
        <AuthProvider>
          <AccountsPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    expect((await screen.findAllByText("GST Depot")).length).toBeGreaterThan(0)
    expect(screen.getByText("GSTIN missing · cannot claim")).toBeTruthy()
    expect(screen.getByText("CN-1")).toBeTruthy()
    expect(screen.getByText("Reversed from claimable ITC")).toBeTruthy()
    expect(screen.getByText("Credit note CN-U could not be split into CGST, SGST, or IGST.")).toBeTruthy()
    expect(screen.getAllByText("₹540").length).toBeGreaterThan(1)
    expect(screen.getAllByText("Less: net claimable ITC").length).toBeGreaterThan(1)
  })

  it("retries after a failed load", async () => {
    summary.mockRejectedValueOnce(new Error("nope"))
    render(
      <MemoryRouter>
        <AuthProvider>
          <AccountsPage />
        </AuthProvider>
      </MemoryRouter>,
    )
    expect(await screen.findByText("GST summary could not be loaded.")).toBeTruthy()
    summary.mockResolvedValueOnce(empty)
    await userEvent.click(screen.getByRole("button", { name: "Try again" }))
    expect(await screen.findByText("GSTR-1")).toBeTruthy()
  })
})
