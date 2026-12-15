import { fireEvent, render, screen, waitFor } from "@testing-library/react"
import { beforeEach, describe, expect, it, vi } from "vitest"
import type { ForecastRequest, ForecastResponse } from "../../types/simulation"
import type { SetupSnapshot } from "../../types/setup"
import { emptyDraft, fieldIssues, forecastPayload, requiredExpenseTotal } from "./forecastForm"
import { SimulationPage } from "./SimulationPage"

const fetchSetup = vi.hoisted(() => vi.fn())
const runForecast = vi.hoisted(() => vi.fn())

vi.mock("../../services/setup", () => ({ fetchSetup }))
vi.mock("../../services/simulation", () => ({ runForecast }))

function expense(name: string, optional: boolean, active: boolean, amount: string | null) {
  return {
    id: name.length,
    code: name.toLowerCase(),
    name,
    amount,
    due_day: 1,
    payment_method: "bank" as const,
    currency_code: "INR",
    is_optional: optional,
    is_system: true,
    is_active: active,
    sort_order: 1,
    updated_at: "2026-12-15T00:00:00Z",
  }
}

function snapshot(expenses: ReturnType<typeof expense>[]): SetupSnapshot {
  return {
    status: "in_progress",
    progress: { total: 2, completed: 0, skipped: 0, pending: 2 },
    steps: [],
    expenses,
  }
}

const incomplete = snapshot([
  expense("Rent", false, true, null),
  expense("Salaries", false, true, null),
  expense("Electricity", false, true, null),
  expense("Internet and phone", false, true, null),
  expense("Loan EMI", true, true, null),
])

const ready = snapshot([
  expense("Rent", false, true, "10000.00"),
  expense("Salaries", false, true, "20000.00"),
  expense("Electricity", false, true, "5000.00"),
  expense("Internet and phone", false, true, "3000.00"),
  expense("Loan EMI", true, true, null),
])

function band(low: number, likely: number, high: number) {
  return { low, likely, high }
}

function stubForecast(): ForecastResponse {
  return {
    sales: band(500, 600, 700),
    profit: band(-30, -10, 20),
    lowest_cash: band(-5, 40, 80),
    shortfall_probability: 0.126,
    season_source: "flat",
    months: [
      {
        name: "Dec 26",
        sales: band(500, 600, 700),
        profit: band(-30, -10, 20),
        money_in: band(550, 650, 750),
        paid_to_suppliers: band(100, 120, 140),
        fixed_expenses: 50,
        closing_cash: band(-5, 40, 80),
      },
    ],
    totals: {
      sales: 600,
      profit: -10,
      money_in: 650,
      paid_to_suppliers: 120,
      fixed_expenses: 50,
    },
  }
}

const zeroFields: Record<string, string> = {
  "Tyres sold": "0",
  "Tyres bought": "0",
  "Vehicles serviced": "0",
  "Average stock held (tyres)": "0",
  "Average selling price per tyre": "0",
  "Average purchase cost per tyre": "0",
  "True margin": "0",
  "Service charge per vehicle": "0",
  "Cash in hand (₹)": "0",
  "Bank balance (₹)": "0",
  "Fixed expenses a month": "0",
  "Opening customer balance (ex-GST)": "0",
  "Average credit outstanding (ex-GST)": "0",
  "Opening supplier balance (ex-GST)": "0",
  "We pay suppliers in": "0",
  "Cost of holding stock": "0",
}

function enter(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } })
}

function inputValue(label: string) {
  return (screen.getByLabelText(label) as HTMLInputElement).value
}

function sliderValue(name: string) {
  return (screen.getByRole("slider", { name }) as HTMLInputElement).value
}

function fill(fields: Record<string, string>, horizon = "1") {
  for (const [label, value] of Object.entries(fields)) {
    enter(label, value)
  }
  if (horizon) {
    fireEvent.change(screen.getByLabelText("Forecast horizon"), { target: { value: horizon } })
  }
}

beforeEach(() => {
  fetchSetup.mockReset()
  runForecast.mockReset()
  fetchSetup.mockResolvedValue(incomplete)
  runForecast.mockResolvedValue(stubForecast())
})

describe("forecast form", () => {
  it("keeps a blank draft from becoming a request", () => {
    expect(forecastPayload(emptyDraft())).toBeNull()
    expect(fieldIssues(emptyDraft()).some((issue) => issue.kind === "blank")).toBe(true)
  })

  it("sends zero when the dealer enters zero", () => {
    const draft = emptyDraft()
    for (const key of Object.keys(draft.levels) as (keyof typeof draft.levels)[]) {
      draft.levels[key] = "0"
    }
    for (const key of Object.keys(draft.money) as (keyof typeof draft.money)[]) {
      draft.money[key] = "0"
    }
    draft.horizon = "1"
    const payload = forecastPayload(draft)
    expect(payload?.tyres_sold).toBe(0)
    expect(payload?.cash_in_hand).toBe(0)
    expect(payload?.bank_balance).toBe(0)
    expect(payload?.fixed_expenses).toBe(0)
    expect(payload?.supplier_days).toBe(0)
    expect(payload?.margin_swing).toBe(1.5)
    expect(payload).not.toHaveProperty("as_of")
    expect(payload).not.toHaveProperty("season")
  })

  it("offers a setup total only when every required amount exists", () => {
    expect(requiredExpenseTotal(incomplete.expenses)).toEqual({
      ready: false,
      missing: ["Rent", "Salaries", "Electricity", "Internet and phone"],
    })
    expect(requiredExpenseTotal(ready.expenses)).toEqual({ ready: true, total: "38000" })
    expect(
      requiredExpenseTotal([
        { name: "Rent", is_optional: false, is_active: false, amount: null },
        { name: "Salaries", is_optional: false, is_active: true, amount: "10.50" },
        { name: "Loan EMI", is_optional: true, is_active: true, amount: "99.00" },
      ]),
    ).toEqual({ ready: true, total: "10.50" })
  })
})

describe("Simulation page", () => {
  it("starts blank, shows the balance help, and does not call the forecast", async () => {
    render(<SimulationPage />)
    await waitFor(() => expect(fetchSetup).toHaveBeenCalled())
    expect(runForecast).not.toHaveBeenCalled()
    expect(inputValue("Tyres sold")).toBe("")
    expect(inputValue("Cash in hand (₹)")).toBe("")
    expect(inputValue("Bank balance (₹)")).toBe("")
    expect(inputValue("Fixed expenses a month")).toBe("")
    expect(sliderValue("Tyres sold can swing")).toBe("12")
    expect(sliderValue("True margin can swing")).toBe("1.5")
    expect(screen.getByText("What customers owe today, before GST. Used once, in month one.")).toBeTruthy()
    expect(screen.getByText(/The ongoing credit level you want to carry/)).toBeTruthy()
    expect(screen.getByText(/What is owed to suppliers today, before GST/)).toBeTruthy()
    expect(screen.getByText(/Still needed: Tyres sold/)).toBeTruthy()
    expect(screen.queryByRole("button", { name: "Use this total" })).toBeNull()
    expect(document.body.textContent).not.toMatch(/600,?000|190,?000|6,00,000|1,90,000/)
    expect(screen.queryByText(/Yours/)).toBeNull()
  })

  it("opens a blank buy-ahead tab and does not call the forecast", async () => {
    render(<SimulationPage />)
    fireEvent.click(screen.getByRole("tab", { name: "Price change: buy ahead?" }))
    expect((screen.getByLabelText("Brand") as HTMLInputElement).value).toBe("")
    expect(screen.getByText("Nothing here reads a catalogue or places an order.")).toBeTruthy()
    expect(screen.queryByLabelText("Tyres sold")).toBeNull()
    await waitFor(() => expect(fetchSetup).toHaveBeenCalled())
    expect(runForecast).not.toHaveBeenCalled()
  })

  it("does not call the API while a required figure is missing", async () => {
    render(<SimulationPage />)
    const rest = { ...zeroFields }
    delete rest["Tyres sold"]
    fill(rest)
    await waitFor(() => expect(fetchSetup).toHaveBeenCalled())
    expect(runForecast).not.toHaveBeenCalled()
    expect(screen.getByText(/Still needed: Tyres sold/)).toBeTruthy()
  })

  it("sends zeros, then rejects an invalid margin without another request", async () => {
    render(<SimulationPage />)
    fill(zeroFields)
    await waitFor(() => expect(runForecast).toHaveBeenCalledTimes(1))
    const body = runForecast.mock.calls[0][0] as ForecastRequest
    expect(body.tyres_sold).toBe(0)
    expect(body.bank_balance).toBe(0)
    expect(body.fixed_expenses).toBe(0)
    expect(body.customer_balance).toBe(0)
    expect(body.supplier_days).toBe(0)
    expect(body.tyres_sold_swing).toBe(12)
    expect(body.margin_swing).toBe(1.5)
    expect(body.horizon_months).toBe(1)
    expect(body).not.toHaveProperty("as_of")
    expect(body).not.toHaveProperty("season")

    enter("True margin", "61")
    expect((await screen.findAllByText("True margin must be from −20 to 60.")).length).toBeGreaterThan(0)
    expect(runForecast).toHaveBeenCalledTimes(1)
  })

  it("renders the four figures, the chart, and the table from the response", async () => {
    render(<SimulationPage />)
    fill(zeroFields)
    expect(await screen.findByText("Sales, likely")).toBeTruthy()
    expect(screen.getByText("Profit, likely")).toBeTruthy()
    expect(screen.getByText("Lowest cash + bank")).toBeTruthy()
    expect(screen.getByText("Chance cash runs short")).toBeTruthy()
    expect(screen.getByText("13%")).toBeTruthy()
    expect(screen.getByText("Season is flat because no sales history is available. Results are before GST.")).toBeTruthy()
    expect(screen.getByRole("figure", { name: "Cash flow by month" })).toBeTruthy()
    expect(screen.getByText("Money in")).toBeTruthy()
    fireEvent.click(screen.getByRole("button", { name: "Show table" }))
    expect(screen.getByText("Dec 26")).toBeTruthy()
    expect(screen.getByText("Total, likely")).toBeTruthy()
    expect(screen.getByRole("button", { name: "Hide table" })).toBeTruthy()
  })

  it("fills the editable expense field only when the dealer uses the setup total", async () => {
    fetchSetup.mockResolvedValue(ready)
    render(<SimulationPage />)
    expect(await screen.findByRole("button", { name: "Use this total" })).toBeTruthy()
    expect(screen.getByText(/Suggested from Dealer Setup/).textContent).toContain("₹38,000")
    expect(inputValue("Fixed expenses a month")).toBe("")
    fireEvent.click(screen.getByRole("button", { name: "Use this total" }))
    expect(inputValue("Fixed expenses a month")).toBe("38000")
    expect(screen.getByText("Filled from Dealer Setup. You can change it.")).toBeTruthy()
    enter("Fixed expenses a month", "10")
    expect(screen.getByText("Entered for this forecast.")).toBeTruthy()
    expect(inputValue("Fixed expenses a month")).toBe("10")
  })

  it("resets typed levels and restores the swing defaults", async () => {
    render(<SimulationPage />)
    enter("Tyres sold", "80")
    fireEvent.change(screen.getByRole("slider", { name: "Tyres sold can swing" }), { target: { value: "20" } })
    fireEvent.click(screen.getByRole("button", { name: "Reset" }))
    expect(inputValue("Tyres sold")).toBe("")
    expect(sliderValue("Tyres sold can swing")).toBe("12")
    expect(runForecast).not.toHaveBeenCalled()
  })

  it("shows a forecast error from the API", async () => {
    runForecast.mockRejectedValue(new Error("down"))
    render(<SimulationPage />)
    fill(zeroFields)
    expect((await screen.findByRole("alert")).textContent).toContain("The forecast could not be run.")
  })
})
