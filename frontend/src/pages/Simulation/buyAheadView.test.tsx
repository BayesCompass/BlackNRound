import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { beforeEach, describe, expect, it, vi } from "vitest"
import type { BuyAheadRequest, BuyAheadResponse, BuyAheadSizeResult } from "../../types/buyAhead"
import {
  buyAheadPayload,
  emptyBuyAheadDraft,
  emptySizeRow,
  orderMessage,
  visibleSizes,
  workshopToday,
} from "./buyAheadForm"
import { SimulationPage } from "./SimulationPage"

const fetchSetup = vi.hoisted(() => vi.fn())
const runForecast = vi.hoisted(() => vi.fn())
const runBuyAhead = vi.hoisted(() => vi.fn())

vi.mock("../../services/setup", () => ({ fetchSetup }))
vi.mock("../../services/simulation", () => ({ runForecast }))
vi.mock("../../services/buyAhead", () => ({ runBuyAhead }))

const noOrder =
  "a scenario can be entered, and a reliable order quantity cannot be calculated until stock and the last 90 days of sales are available."

function size(overrides: Partial<BuyAheadSizeResult> = {}): BuyAheadSizeResult {
  return {
    size: "195/65 R15",
    pattern: "Pilot",
    monthly_pace: 10,
    expected_stock: 0,
    quantity: 30,
    saving: 12000,
    holding_cost: 3600,
    credit: 0,
    weeks_stock_now: 2,
    weeks_covered_after: 13,
    ...overrides,
  }
}

function response(overrides: Partial<BuyAheadResponse> = {}): BuyAheadResponse {
  return {
    order_possible: true,
    excluded_count: 1,
    brand: "Example",
    effective_on: "2027-01-14",
    price_change_percent: 10,
    sizes: [size(), size({ size: "145/80 R12", pattern: "", quantity: 0, saving: 0, weeks_covered_after: 1 })],
    recommended_week: 13,
    week: 13,
    quantity: 30,
    saving: 12000,
    holding_cost: 3600,
    net_saving: 8400,
    money_needed: 141600,
    cash_left: 358400,
    credit: 0,
    credit_claimable: false,
    weekly_net_savings: [0, 784, 1900, 2604, 3276, 4224, 4816, 5376, 5904, 6636, 7084, 7500, 8064, 8400],
    ...overrides,
  }
}

function enter(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } })
}

function openBuy() {
  render(<SimulationPage />)
  fireEvent.click(screen.getByRole("tab", { name: "Price change: buy ahead?" }))
}

function fillScenario(price = "10") {
  enter("Brand", "Example")
  enter("Price change (%)", price)
  enter("From", "2099-06-01")
  enter("Holding cost a month (%)", "2")
  enter("Cash in hand (₹)", "300000")
  enter("Bank balance (₹)", "200000")
}

beforeEach(() => {
  fetchSetup.mockReset()
  runForecast.mockReset()
  runBuyAhead.mockReset()
  fetchSetup.mockResolvedValue({
    status: "in_progress",
    progress: { total: 0, completed: 0, skipped: 0, pending: 0 },
    steps: [],
    expenses: [],
  })
  runForecast.mockResolvedValue({})
  runBuyAhead.mockResolvedValue(response())
})

describe("buy-ahead form", () => {
  it("keeps a blank draft from becoming a request", () => {
    expect(buyAheadPayload(emptyBuyAheadDraft(), null, "2026-12-15")).toBeNull()
  })

  it("sends a typed zero and omits the week and anchor date", () => {
    const draft = emptyBuyAheadDraft()
    draft.brand = " Example "
    draft.price_change_percent = "0"
    draft.effective_on = "2026-12-16"
    draft.holding_cost_percent = "0.5"
    draft.cash_in_hand = "0"
    draft.bank_balance = "0"
    const row = emptySizeRow()
    row.size = "195/65 R15"
    row.pattern = "  "
    row.sold_90 = "2"
    row.stock = "0"
    row.purchase_cost = "0"
    draft.sizes = [row]
    const payload = buyAheadPayload(draft, null, "2026-12-15")
    expect(payload?.brand).toBe("Example")
    expect(payload?.price_change_percent).toBe(0)
    expect(payload?.cash_in_hand).toBe(0)
    expect(payload?.sizes?.[0]?.sold_90).toBe(2)
    expect(payload?.sizes?.[0]?.pattern).toBe("")
    expect(payload).not.toHaveProperty("weeks")
    expect(payload).not.toHaveProperty("as_of")
  })

  it("does not turn a missing size figure into zero", () => {
    const draft = emptyBuyAheadDraft()
    draft.brand = "Example"
    draft.price_change_percent = "10"
    draft.effective_on = "2026-12-16"
    draft.holding_cost_percent = "2"
    draft.cash_in_hand = "1"
    draft.bank_balance = "1"
    const row = emptySizeRow()
    row.size = "195/65 R15"
    draft.sizes = [row]
    expect(buyAheadPayload(draft, null, "2026-12-15")).toBeNull()
  })

  it("rejects a date on the workshop day", () => {
    const draft = emptyBuyAheadDraft()
    draft.brand = "Example"
    draft.price_change_percent = "10"
    draft.effective_on = "2026-12-15"
    draft.holding_cost_percent = "2"
    draft.cash_in_hand = "1"
    draft.bank_balance = "1"
    expect(buyAheadPayload(draft, null, workshopToday(new Date("2026-12-15T12:00:00+05:30")))).toBeNull()
    draft.effective_on = "2026-12-16"
    expect(buyAheadPayload(draft, null, "2026-12-15")?.effective_on).toBe("2026-12-16")
  })

  it("builds copy text only for a rise with a quantity", () => {
    const text = orderMessage(response())
    expect(text).toBe("Example\nExample 195/65 R15 Pilot × 30\nTotal 30 tyres. Please deliver before 14 Jan 2027.")
    expect(orderMessage(response({ price_change_percent: 0, order_possible: false, quantity: 0 }))).toBeNull()
    expect(orderMessage(response({ price_change_percent: -5, order_possible: false, quantity: 0 }))).toBeNull()
  })

  it("filters the size table the way the HTML does", () => {
    const rise = response()
    expect(visibleSizes(rise).map((item) => item.size)).toEqual(["195/65 R15"])
    const fall = response({
      price_change_percent: -5,
      order_possible: false,
      quantity: 0,
      sizes: [size({ credit: 6000, quantity: 0 }), size({ size: "145/80 R12", credit: 0, quantity: 0 })],
    })
    expect(visibleSizes(fall).map((item) => item.size)).toEqual(["195/65 R15"])
    expect(visibleSizes(response({ price_change_percent: 0 }))).toEqual([])
  })
})

describe("Buy-ahead tab", () => {
  it("shows the no-order explanation when no sizes are entered", async () => {
    runBuyAhead.mockResolvedValue(
      response({
        order_possible: false,
        excluded_count: 0,
        sizes: [],
        message: noOrder,
        quantity: undefined,
        weekly_net_savings: undefined,
      }),
    )
    openBuy()
    fillScenario()
    await waitFor(() => expect(runBuyAhead).toHaveBeenCalledTimes(1))
    const body = runBuyAhead.mock.calls[0][0] as BuyAheadRequest
    expect(body.brand).toBe("Example")
    expect(body.sizes).toEqual([])
    expect(body).not.toHaveProperty("weeks")
    expect(body).not.toHaveProperty("as_of")
    expect(screen.getByText(noOrder)).toBeTruthy()
    expect(screen.queryByText("Extra tyres to buy")).toBeNull()
  })

  it("shows a rise, then the selected week and the cash warning", async () => {
    runBuyAhead.mockImplementation(async (body: BuyAheadRequest) => {
      if (body.weeks === 10) {
        return response({
          recommended_week: 9,
          week: 10,
          quantity: 23,
          saving: 9200,
          holding_cost: 2116,
          net_saving: 7084,
          money_needed: 108560,
          cash_left: 91440,
          sizes: [size({ quantity: 23, weeks_covered_after: 10, expected_stock: 1.5 })],
        })
      }
      return response()
    })
    openBuy()
    fillScenario()
    fireEvent.click(screen.getByRole("button", { name: "Add a size" }))
    enter("Size 1", "195/65 R15")
    enter("Pattern 1", "Pilot")
    enter("Sold in 90 days 1", "30")
    enter("Stock now 1", "5")
    enter("Purchase cost ex-GST 1", "4000")
    await waitFor(() => expect(screen.getByText("Buy 30 extra Example tyres in the week before 14 Jan 2027.")).toBeTruthy())
    expect(screen.getByText("₹1.4 L")).toBeTruthy()
    expect(screen.queryByText("145/80 R12")).toBeNull()
    const firstRow = screen.getByText("195/65 R15").closest("tr")
    expect(firstRow?.textContent).toContain("5")
    expect(firstRow?.textContent).toContain("2")
    expect(firstRow?.textContent).toContain("13")
    fireEvent.change(screen.getByLabelText("Weeks to buy ahead"), { target: { value: "10" } })
    await waitFor(() => expect(runBuyAhead.mock.calls.some((call) => (call[0] as BuyAheadRequest).weeks === 10)).toBe(true))
    expect(screen.getByText(/too low: buy fewer weeks/)).toBeTruthy()
    expect(screen.getByText(/Best: 9 weeks/)).toBeTruthy()
    const nextRow = screen.getByText("195/65 R15").closest("tr")
    expect(nextRow?.textContent).toContain("23")
    expect(nextRow?.textContent).toContain("2")
  })

  it("shows a claimable fall without a week chart or copy", async () => {
    runBuyAhead.mockResolvedValue(
      response({
        price_change_percent: -5,
        order_possible: false,
        quantity: 0,
        credit: 6000,
        credit_claimable: true,
        recommended_week: 0,
        week: 0,
        weekly_net_savings: Array(14).fill(0),
        sizes: [size({ quantity: 0, credit: 6000, expected_stock: 30, weeks_stock_now: 17, weeks_covered_after: 13 })],
      }),
    )
    openBuy()
    fillScenario("-5")
    await waitFor(() => expect(screen.getByText(/Don’t buy ahead/)).toBeTruthy())
    expect(screen.queryByLabelText("Weeks to buy ahead")).toBeNull()
    expect(screen.queryByRole("button", { name: "Make order" })).toBeNull()
    expect(screen.getAllByText("₹6.0k").length).toBeGreaterThan(0)
    const row = screen.getByText("195/65 R15").closest("tr")
    expect(row?.textContent).toContain("17")
  })

  it("keeps a credit below ₹500 visible and says nothing to claim", async () => {
    runBuyAhead.mockResolvedValue(
      response({
        price_change_percent: -5,
        order_possible: false,
        quantity: 0,
        credit: 499,
        credit_claimable: false,
        sizes: [size({ quantity: 0, credit: 499, expected_stock: 30 })],
      }),
    )
    openBuy()
    fillScenario("-5")
    await waitFor(() => expect(screen.getByText(/Calculated credit ₹499/)).toBeTruthy())
    expect(screen.queryByRole("button", { name: "Make order" })).toBeNull()
  })

  it("treats a zero price change as neither a fall nor an order", async () => {
    runBuyAhead.mockResolvedValue(
      response({
        price_change_percent: 0,
        order_possible: false,
        quantity: 0,
        credit: 0,
        credit_claimable: false,
        weekly_net_savings: Array(14).fill(0),
        sizes: [size({ quantity: 0, credit: 0 })],
      }),
    )
    openBuy()
    fillScenario("0")
    await waitFor(() => expect(screen.getByText("No price change.")).toBeTruthy())
    expect(screen.queryByText(/Don’t buy ahead/)).toBeNull()
    expect(screen.queryByText(/nothing to claim/)).toBeNull()
    expect(screen.queryByLabelText("Weeks to buy ahead")).toBeNull()
    expect(screen.queryByRole("button", { name: "Make order" })).toBeNull()
  })

  it("names sizes that were excluded", async () => {
    runBuyAhead.mockResolvedValue(
      response({
        order_possible: false,
        excluded_count: 3,
        sizes: [],
        quantity: undefined,
        weekly_net_savings: undefined,
        message: undefined,
      }),
    )
    openBuy()
    fillScenario()
    await waitFor(() =>
      expect(screen.getByText("None of these sizes sold 3 or more in the last 90 days, so there is no recommendation.")).toBeTruthy(),
    )
  })

  it("copies the suggested order and does not ask again", async () => {
    const writeText = vi.fn().mockResolvedValue(undefined)
    Object.assign(navigator, { clipboard: { writeText } })
    openBuy()
    fillScenario()
    await waitFor(() => expect(screen.getByRole("button", { name: "Make order" })).toBeTruthy())
    const calls = runBuyAhead.mock.calls.length
    fireEvent.click(screen.getByRole("button", { name: "Make order" }))
    expect(screen.getByText(/Please deliver before 14 Jan 2027/)).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "Copy order to send" }))
    await waitFor(() => expect(writeText).toHaveBeenCalledWith(orderMessage(response())))
    expect(runBuyAhead).toHaveBeenCalledTimes(calls)
  })

  it("prefills cash one way from the forecast tab", async () => {
    render(<SimulationPage />)
    enter("Cash in hand (₹)", "200000")
    enter("Bank balance (₹)", "100000")
    fireEvent.click(screen.getByRole("tab", { name: "Price change: buy ahead?" }))
    expect((screen.getByLabelText("Cash in hand (₹)") as HTMLInputElement).value).toBe("200000")
    expect((screen.getByLabelText("Bank balance (₹)") as HTMLInputElement).value).toBe("100000")
    enter("Cash in hand (₹)", "50")
    fireEvent.click(screen.getByRole("tab", { name: "Month by month" }))
    expect((screen.getByLabelText("Cash in hand (₹)") as HTMLInputElement).value).toBe("200000")
    enter("Cash in hand (₹)", "999")
    fireEvent.click(screen.getByRole("tab", { name: "Price change: buy ahead?" }))
    expect((screen.getByLabelText("Cash in hand (₹)") as HTMLInputElement).value).toBe("50")
    expect(runForecast).not.toHaveBeenCalled()
  })

  it("does not submit a date that is not after the workshop day", async () => {
    openBuy()
    fillScenario()
    await waitFor(() => expect(runBuyAhead).toHaveBeenCalled())
    runBuyAhead.mockClear()
    enter("From", "2000-01-01")
    expect(screen.getByText("Pick a date after today.")).toBeTruthy()
    expect(runBuyAhead).not.toHaveBeenCalled()
  })
})
