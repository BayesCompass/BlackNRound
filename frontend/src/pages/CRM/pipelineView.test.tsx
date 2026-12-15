import { fireEvent, render, screen, waitFor, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { AxiosError } from "axios"
import { beforeEach, describe, expect, it, vi } from "vitest"
import type { PipelineAccount, PipelineAccountPatch, PipelineCallDraft, PipelineList, PipelineStage } from "../../types/crm"
import { shortDate } from "./labels"
import { PipelinePage } from "./PipelinePage"
import { workshopToday } from "./pipelineView"

const fetchPipeline = vi.hoisted(() => vi.fn())
const createPipelineAccount = vi.hoisted(() => vi.fn())
const updatePipelineAccount = vi.hoisted(() => vi.fn())
const addPipelineCall = vi.hoisted(() => vi.fn())
const updateWeeklyTarget = vi.hoisted(() => vi.fn())

vi.mock("../../services/crm", () => ({
  fetchPipeline,
  createPipelineAccount,
  updatePipelineAccount,
  addPipelineCall,
  updateWeeklyTarget,
}))

const today = workshopToday()

function shift(iso: string, days: number) {
  const [year, month, day] = iso.split("-").map(Number)
  const date = new Date(Date.UTC(year, month - 1, day))
  date.setUTCDate(date.getUTCDate() + days)
  return date.toISOString().slice(0, 10)
}

function account(overrides: Partial<PipelineAccount> & Pick<PipelineAccount, "id" | "business_name" | "stage">): PipelineAccount {
  return {
    business_type: "taxi_operator",
    contact_name: null,
    mobile: null,
    vehicle_count: 0,
    tyres_per_year: 0,
    current_supplier: "Not known",
    next_follow_up: today,
    call_count: 0,
    last_call: null,
    calls: [],
    ...overrides,
  }
}

function summary(overrides: Partial<PipelineList["summary"]> = {}): PipelineList["summary"] {
  return {
    calls_this_week: 0,
    calls_last_week: 0,
    target_met: false,
    shortfall: 20,
    due_today: 1,
    overdue: 1,
    open_tyres_per_year: 40,
    open_account_count: 3,
    won_account_count: 1,
    stuck_stage: "contacted",
    stuck_count: 1,
    largest_open_account_id: 1,
    weeks: [{ start: shift(today, -6), end: today, calls: 0 }],
    ...overrides,
  }
}

let list: PipelineList

function baseList(): PipelineList {
  const older = shift(today, -2)
  const yesterday = shift(today, -1)
  const nextWeek = shift(today, 7)
  return {
    weekly_call_target: 20,
    summary: summary(),
    items: [
      account({
        id: 1,
        business_name: "City Cabs",
        contact_name: "Rajan",
        mobile: "9847012345",
        vehicle_count: 12,
        tyres_per_year: 40,
        stage: "lead",
        next_follow_up: today,
      }),
      account({
        id: 2,
        business_name: "Harbour Fleet",
        business_type: "fleet",
        contact_name: "Meera",
        mobile: "9847099999",
        vehicle_count: 8,
        tyres_per_year: 10,
        current_supplier: "Dealer in Aluva",
        stage: "contacted",
        next_follow_up: yesterday,
        call_count: 1,
        calls: [{ id: 7, call_date: older, outcome: "interested", note: "Asked for a fleet price" }],
        last_call: { id: 7, call_date: older, outcome: "interested", note: "Asked for a fleet price" },
      }),
      account({
        id: 3,
        business_name: "School Run",
        business_type: "school_buses",
        stage: "quote",
        next_follow_up: nextWeek,
        tyres_per_year: 8,
      }),
      account({
        id: 4,
        business_name: "Depot Won",
        stage: "won",
        next_follow_up: today,
        tyres_per_year: 4,
      }),
      account({
        id: 5,
        business_name: "Old Route",
        stage: "lost",
        next_follow_up: null,
        call_count: 1,
        calls: [{ id: 8, call_date: older, outcome: "lost", note: null }],
        last_call: { id: 8, call_date: older, outcome: "lost", note: null },
      }),
    ],
  }
}

function replace(next: PipelineAccount) {
  list = { ...list, items: list.items.map((item) => (item.id === next.id ? next : item)) }
  return next
}

beforeEach(() => {
  list = baseList()
  fetchPipeline.mockReset()
  fetchPipeline.mockImplementation(async () => list)
  createPipelineAccount.mockReset()
  updatePipelineAccount.mockReset()
  addPipelineCall.mockReset()
  updateWeeklyTarget.mockReset()
})

async function openPage() {
  const user = userEvent.setup()
  render(<PipelinePage />)
  await screen.findByRole("region", { name: "Lead" })
  return user
}

describe("Pipeline board", () => {
  it("shows five stages, supported card facts, and no order claim on Won", async () => {
    await openPage()
    for (const name of ["Lead", "Contacted", "Quote", "Won", "Lost"]) {
      expect(screen.getByRole("region", { name })).toBeTruthy()
    }
    const won = screen.getByRole("article", { name: "Depot Won" })
    expect(within(won).getByText("Buys from: Not known")).toBeTruthy()
    expect(within(won).getByText("Not called yet")).toBeTruthy()
    expect(within(won).getByText("Call today")).toBeTruthy()
    expect(within(won).queryByText("First order placed")).toBeNull()
    expect(within(won).queryByRole("button", { name: "Move forward" })).toBeNull()
    expect(within(won).getByRole("button", { name: "Move back" })).toBeTruthy()

    const lost = screen.getByRole("article", { name: "Old Route" })
    expect(within(lost).queryByText(/Call /)).toBeNull()
    expect(within(lost).queryByText(/Due /)).toBeNull()
    expect(within(lost).queryByRole("button", { name: "Move back" })).toBeNull()
    expect(within(lost).queryByRole("button", { name: "Move forward" })).toBeNull()

    const lead = screen.getByRole("article", { name: "City Cabs" })
    expect(within(lead).getByText("Rajan · 12 vehicles")).toBeTruthy()
    expect(within(lead).getByText("40 tyres a year")).toBeTruthy()
    expect(within(lead).queryByRole("button", { name: "Move back" })).toBeNull()
    expect(within(screen.getByRole("article", { name: "Harbour Fleet" })).getByText(`Due ${shortDate(shift(today, -1))}`)).toBeTruthy()
    expect(screen.getByText("0 / 20")).toBeTruthy()
    expect(screen.getByText("20 short of target · last week 0")).toBeTruthy()
    expect(screen.getByText("40")).toBeTruthy()
    expect(screen.queryByText(/Fleet customers/)).toBeNull()
    expect(screen.queryByText(/credit days/)).toBeNull()
    expect(screen.queryByText(/₹/)).toBeNull()
  })

  it("filters cards and leaves the KPI and snapshot figures in place", async () => {
    const user = await openPage()
    await user.type(screen.getByRole("textbox", { name: "Search businesses" }), "Harbour")
    expect(screen.queryByRole("article", { name: "City Cabs" })).toBeNull()
    expect(screen.getByRole("article", { name: "Harbour Fleet" })).toBeTruthy()
    expect(screen.getByText("0 / 20")).toBeTruthy()
    expect(screen.getByText("City Cabs: 40 tyres a year. Now at Lead.")).toBeTruthy()
    expect(within(screen.getByRole("region", { name: "Lead" })).getByText("Drop a card here")).toBeTruthy()
  })

  it("moves a card forward, ignores a drop on the same column, and clears a Lost follow-up", async () => {
    updatePipelineAccount.mockImplementation(async (id: number, patch: PipelineAccountPatch) => {
      const current = list.items.find((item) => item.id === id)
      if (!current || !patch.stage) {
        throw new Error("missing account")
      }
      let nextFollow = current.next_follow_up
      if (patch.stage === "lost") {
        nextFollow = null
      } else if (current.stage === "lost" && current.next_follow_up == null) {
        nextFollow = shift(today, 7)
      }
      return replace({ ...current, stage: patch.stage, next_follow_up: nextFollow })
    })
    const user = await openPage()
    const city = screen.getByRole("article", { name: "City Cabs" })
    fireEvent.dragStart(city)
    fireEvent.drop(screen.getByRole("region", { name: "Lead" }))
    expect(updatePipelineAccount).not.toHaveBeenCalled()

    await user.click(within(city).getByRole("button", { name: "Move forward" }))
    await waitFor(() => {
      expect(updatePipelineAccount).toHaveBeenCalledWith(1, { stage: "contacted" })
    })
    expect(within(screen.getByRole("region", { name: "Contacted" })).getByRole("article", { name: "City Cabs" })).toBeTruthy()
  })

  it("drops a card on Lost and can drag it back to Lead", async () => {
    updatePipelineAccount.mockImplementation(async (id: number, patch: { stage: PipelineStage }) => {
      const current = list.items.find((item) => item.id === id)
      if (!current) {
        throw new Error("missing account")
      }
      const nextFollow = patch.stage === "lost" ? null : current.stage === "lost" ? shift(today, 7) : current.next_follow_up
      return replace({ ...current, stage: patch.stage, next_follow_up: nextFollow })
    })
    await openPage()
    const city = screen.getByRole("article", { name: "City Cabs" })
    fireEvent.dragStart(city)
    const lost = screen.getByRole("region", { name: "Lost" })
    fireEvent.dragOver(lost)
    fireEvent.drop(lost)
    const moved = await within(screen.getByRole("region", { name: "Lost" })).findByRole("article", { name: "City Cabs" })
    expect(updatePipelineAccount).toHaveBeenCalledWith(1, { stage: "lost" })
    expect(within(moved).queryByText("Call today")).toBeNull()
    expect(within(moved).queryByText(/Due /)).toBeNull()

    fireEvent.dragStart(moved)
    const lead = screen.getByRole("region", { name: "Lead" })
    fireEvent.drop(lead)
    const returned = await within(lead).findByRole("article", { name: "City Cabs" })
    expect(updatePipelineAccount).toHaveBeenLastCalledWith(1, { stage: "lead" })
    expect(within(returned).getByText(`Call ${shortDate(shift(today, 7))}`)).toBeTruthy()
  })

  it("keeps an invalid business in the dialog and adds a name-only account to Lead", async () => {
    createPipelineAccount.mockImplementation(async (draft: PipelineAccount) => {
      const created = account({
        id: 9,
        business_name: draft.business_name,
        business_type: draft.business_type,
        contact_name: draft.contact_name,
        mobile: draft.mobile,
        vehicle_count: draft.vehicle_count,
        tyres_per_year: draft.tyres_per_year,
        current_supplier: draft.current_supplier || "Not known",
        stage: "lead",
        next_follow_up: today,
      })
      list = { ...list, items: [created, ...list.items] }
      return created
    })
    const user = await openPage()
    await user.click(screen.getByRole("button", { name: "+ Business" }))
    const dialog = screen.getByRole("dialog", { name: "Add a business" })
    await user.click(within(dialog).getByRole("button", { name: "Add business" }))
    expect(within(dialog).getByRole("alert").textContent).toBe("Enter the business name.")
    expect(createPipelineAccount).not.toHaveBeenCalled()

    await user.type(within(dialog).getByRole("textbox", { name: "Business name" }), "Harbour Lines")
    await user.type(within(dialog).getByRole("textbox", { name: "Phone" }), "98470")
    await user.click(within(dialog).getByRole("button", { name: "Add business" }))
    expect(within(dialog).getByRole("alert").textContent).toBe("Enter a 10-digit mobile number, or leave the phone blank.")
    expect(createPipelineAccount).not.toHaveBeenCalled()

    await user.clear(within(dialog).getByRole("textbox", { name: "Phone" }))
    await user.click(within(dialog).getByRole("button", { name: "Add business" }))
    await waitFor(() => {
      expect(createPipelineAccount).toHaveBeenCalledWith({
        business_name: "Harbour Lines",
        business_type: "taxi_operator",
        contact_name: null,
        mobile: null,
        vehicle_count: 0,
        tyres_per_year: 0,
        current_supplier: "",
      })
    })
    expect(screen.queryByRole("dialog")).toBeNull()
    expect(screen.getByText("Business added · follow-up today")).toBeTruthy()
    expect(screen.queryByText(/first call today/)).toBeNull()
    const card = await screen.findByRole("article", { name: "Harbour Lines" })
    expect(within(card).getByText("Not called yet")).toBeTruthy()
    expect(within(card).getByText("Call today")).toBeTruthy()
    expect(within(card).getByText("Buys from: Not known")).toBeTruthy()
    expect(within(screen.getByRole("region", { name: "Lead" })).getByRole("article", { name: "Harbour Lines" })).toBeTruthy()
  })

  it("edits account details without sending a stage", async () => {
    updatePipelineAccount.mockImplementation(async (id: number, patch: PipelineAccountPatch) => {
      const current = list.items.find((item) => item.id === id)
      if (!current) {
        throw new Error("missing account")
      }
      return replace({ ...current, ...patch })
    })
    const user = await openPage()
    await user.click(within(screen.getByRole("article", { name: "Harbour Fleet" })).getByRole("button", { name: "Open" }))
    const dialog = screen.getByRole("dialog", { name: "Harbour Fleet" })
    const name = within(dialog).getByRole("textbox", { name: "Business name" })
    await user.clear(name)
    await user.click(within(dialog).getByRole("button", { name: "Save details" }))
    expect(within(dialog).getByRole("alert").textContent).toBe("Enter the business name.")
    expect(updatePipelineAccount).not.toHaveBeenCalled()

    await user.type(name, "Harbour Fleet North")
    await user.click(within(dialog).getByRole("button", { name: "Save details" }))
    await waitFor(() => {
      expect(updatePipelineAccount).toHaveBeenCalledTimes(1)
    })
    const patch = updatePipelineAccount.mock.calls[0]?.[1] as PipelineAccountPatch
    expect(patch.business_name).toBe("Harbour Fleet North")
    expect(patch).not.toHaveProperty("stage")
    expect(screen.getByRole("dialog", { name: "Harbour Fleet North" })).toBeTruthy()
  })

  it("records a call on a Lost account, lists every outcome, and updates this week", async () => {
    addPipelineCall.mockImplementation(async (id: number, draft: PipelineCallDraft) => {
      const current = list.items.find((item) => item.id === id)
      if (!current) {
        throw new Error("missing account")
      }
      const stage: PipelineStage = draft.outcome === "won" ? "won" : draft.outcome === "lost" ? "lost" : draft.stage
      const call = { id: 50, call_date: today, outcome: draft.outcome, note: draft.note }
      const callsThisWeek = list.summary.calls_this_week + 1
      const updated = replace({
        ...current,
        stage,
        next_follow_up: stage === "lost" ? null : shift(today, 7),
        calls: [...current.calls, call],
        call_count: current.call_count + 1,
        last_call: call,
      })
      list = {
        ...list,
        summary: {
          ...list.summary,
          calls_this_week: callsThisWeek,
          shortfall: Math.max(list.weekly_call_target - callsThisWeek, 0),
          target_met: callsThisWeek >= list.weekly_call_target,
        },
      }
      return updated
    })
    const user = await openPage()
    await user.click(within(screen.getByRole("article", { name: "Old Route" })).getByRole("button", { name: "Open" }))
    const dialog = screen.getByRole("dialog", { name: "Old Route" })
    const outcome = within(dialog).getByRole("combobox", { name: "Outcome" })
    expect(within(outcome).getAllByRole("option").map((option) => option.textContent)).toEqual([
      "Interested",
      "Call back",
      "Quote sent",
      "Visit booked",
      "Order placed",
      "Not now",
      "No answer",
      "Won",
      "Lost",
    ])
    await user.selectOptions(within(dialog).getByRole("combobox", { name: "Stage" }), "lead")
    await user.click(within(dialog).getByRole("button", { name: "Save call" }))
    await waitFor(() => {
      expect(addPipelineCall).toHaveBeenCalledWith(5, {
        outcome: "interested",
        stage: "lead",
        follow_up: "in_a_week",
        note: null,
      })
    })
    expect(within(dialog).getByText(`${shortDate(today)} · Interested`)).toBeTruthy()
    expect(screen.getByText(`Call saved · Old Route · next call ${shortDate(shift(today, 7))}`)).toBeTruthy()
    expect(screen.getByRole("dialog")).toBeTruthy()
    expect(await screen.findByText("1 / 20")).toBeTruthy()
    expect(screen.getByText("19 short of target · last week 0")).toBeTruthy()
    expect(within(screen.getByRole("region", { name: "Lead" })).getByRole("article", { name: "Old Route" })).toBeTruthy()
  })

  it("shows a Won outcome on the call line without adding an order label", async () => {
    addPipelineCall.mockImplementation(async (id: number, draft: PipelineCallDraft) => {
      const current = list.items.find((item) => item.id === id)
      if (!current) {
        throw new Error("missing account")
      }
      const call = { id: 51, call_date: today, outcome: draft.outcome, note: draft.note }
      return replace({
        ...current,
        stage: "won",
        calls: [...current.calls, call],
        call_count: 1,
        last_call: call,
      })
    })
    const user = await openPage()
    await user.click(within(screen.getByRole("article", { name: "City Cabs" })).getByRole("button", { name: "Open" }))
    const dialog = screen.getByRole("dialog", { name: "City Cabs" })
    await user.selectOptions(within(dialog).getByRole("combobox", { name: "Outcome" }), "won")
    await user.click(within(dialog).getByRole("button", { name: "Save call" }))
    await waitFor(() => {
      expect(addPipelineCall).toHaveBeenCalledWith(
        1,
        expect.objectContaining({ outcome: "won", stage: "lead" }),
      )
    })
    const card = await within(screen.getByRole("region", { name: "Won" })).findByRole("article", { name: "City Cabs" })
    expect(within(card).getByText(`${shortDate(today)} · Won`)).toBeTruthy()
    expect(within(card).queryByText("First order placed")).toBeNull()
  })

  it("saves a weekly target on blur and restores the field when the value is empty or zero", async () => {
    updateWeeklyTarget.mockImplementation(async (value: number) => {
      list = {
        ...list,
        weekly_call_target: value,
        summary: { ...list.summary, shortfall: Math.max(value - list.summary.calls_this_week, 0), target_met: false },
      }
      return { weekly_call_target: value }
    })
    const user = await openPage()
    const input = screen.getByLabelText("Weekly call target") as HTMLInputElement
    await user.clear(input)
    await user.tab()
    expect(updateWeeklyTarget).not.toHaveBeenCalled()
    expect(input.value).toBe("20")

    await user.clear(input)
    await user.type(input, "0")
    await user.tab()
    expect(updateWeeklyTarget).not.toHaveBeenCalled()
    expect(input.value).toBe("20")

    await user.clear(input)
    await user.type(input, "1")
    expect(updateWeeklyTarget).not.toHaveBeenCalled()
    await user.type(input, "5")
    await user.tab()
    await waitFor(() => {
      expect(updateWeeklyTarget).toHaveBeenCalledTimes(1)
      expect(updateWeeklyTarget).toHaveBeenCalledWith(15)
    })
    await waitFor(() => {
      expect((screen.getByLabelText("Weekly call target") as HTMLInputElement).value).toBe("15")
    })
  })

  it("shows four cards and then the rest of the column", async () => {
    list = {
      ...baseList(),
      items: [1, 2, 3, 4, 5].map((id) =>
        account({ id, business_name: `Lead ${id}`, stage: "lead", tyres_per_year: 1, next_follow_up: today }),
      ),
      summary: summary({ largest_open_account_id: 1, open_account_count: 5 }),
    }
    const user = await openPage()
    const lead = screen.getByRole("region", { name: "Lead" })
    expect(within(lead).queryByRole("article", { name: "Lead 5" })).toBeNull()
    await user.click(within(lead).getByRole("button", { name: "+ 1 more" }))
    expect(within(lead).getByRole("article", { name: "Lead 5" })).toBeTruthy()
    await user.click(within(lead).getByRole("button", { name: "Show fewer" }))
    expect(within(lead).queryByRole("article", { name: "Lead 5" })).toBeNull()
    expect(screen.getAllByText("Drop a card here")).toHaveLength(4)
  })

  it("shows the API failure and retries", async () => {
    fetchPipeline.mockReset()
    fetchPipeline.mockRejectedValueOnce(new AxiosError("Network Error"))
    fetchPipeline.mockImplementation(async () => list)
    const user = userEvent.setup()
    render(<PipelinePage />)
    expect(await screen.findByText("The API did not respond.")).toBeTruthy()
    await user.click(screen.getByRole("button", { name: "Try again" }))
    expect(await screen.findByRole("region", { name: "Lead" })).toBeTruthy()
  })

  it("returns focus to the button that opened the dialog", async () => {
    const user = await openPage()
    const opener = screen.getByRole("button", { name: "+ Business" })
    await user.click(opener)
    expect(screen.getByRole("dialog")).toBeTruthy()
    await user.keyboard("{Escape}")
    await waitFor(() => {
      expect(screen.queryByRole("dialog")).toBeNull()
      expect(document.activeElement).toBe(opener)
    })
  })
})
