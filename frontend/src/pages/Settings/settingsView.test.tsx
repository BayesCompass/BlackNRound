import { render, screen, within } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import axios from "axios"
import { MemoryRouter } from "react-router"
import { beforeEach, describe, expect, it, vi } from "vitest"
import {
  fetchActivity,
  fetchBillingRules,
  fetchBusiness,
  fetchDiscounts,
  saveBillingRules,
  fetchLocations,
  fetchSession,
  fetchStaff,
  fetchSuppliers,
  resetStaffPassword,
  saveBusiness,
} from "../../services/settings"
import { fetchDemoMode } from "../../services/demo"
import { SettingsPage } from "./SettingsPage"

vi.mock("../../services/demo", () => ({
  fetchDemoMode: vi.fn(),
}))

vi.mock("../../services/settings", () => ({
  fetchSession: vi.fn(),
  fetchBillingRules: vi.fn(),
  fetchBusiness: vi.fn(),
  saveBillingRules: vi.fn(),
  fetchLocations: vi.fn(),
  fetchSuppliers: vi.fn(),
  fetchStaff: vi.fn(),
  fetchDiscounts: vi.fn(),
  fetchActivity: vi.fn(),
  signIn: vi.fn(),
  changePassword: vi.fn(),
  saveBusiness: vi.fn(),
  saveGst: vi.fn(),
  saveLogo: vi.fn(),
  removeLogo: vi.fn(),
  finishWizard: vi.fn(),
  createLocation: vi.fn(),
  updateLocation: vi.fn(),
  removeLocation: vi.fn(),
  createSupplier: vi.fn(),
  updateSupplier: vi.fn(),
  createStaff: vi.fn(),
  updateStaff: vi.fn(),
  resetStaffPassword: vi.fn(),
}))

const session = vi.mocked(fetchSession)
const demo = vi.mocked(fetchDemoMode)
const suppliers = vi.mocked(fetchSuppliers)
const business = vi.mocked(fetchBusiness)
const rules = vi.mocked(fetchBillingRules)
const saveRules = vi.mocked(saveBillingRules)
const locations = vi.mocked(fetchLocations)
const staff = vi.mocked(fetchStaff)
const discounts = vi.mocked(fetchDiscounts)
const activity = vi.mocked(fetchActivity)
const save = vi.mocked(saveBusiness)
const reset = vi.mocked(resetStaffPassword)

const owner = {
  id: 1,
  name: "Settings Owner",
  mobile: "9000000401",
  role: "owner" as const,
  must_change_password: false,
  all_locations: true,
  location_ids: [],
  discount_cap: "15.00",
  modules: ["dashboard", "settings"],
  actions: ["staff", "business", "locations", "suppliers", "discount_caps", "activity"],
  capabilities: {
    analytics_scope: "full" as const,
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

function renderSettings() {
  render(
    <MemoryRouter>
      <SettingsPage />
    </MemoryRouter>,
  )
}

describe("Settings tab", () => {
  beforeEach(() => {
    session.mockReset()
    demo.mockReset()
    demo.mockResolvedValue(false)
    suppliers.mockReset()
    business.mockReset()
    rules.mockReset()
    saveRules.mockReset()
    rules.mockResolvedValue({
      bill_prefix: "INV/26-27/",
      next_bill_number: 1,
      next_bill_label: "INV/26-27/0001",
      bill_footer: "",
      owner_percent: "15.00",
      manager_percent: "10.00",
      counter_percent: "5.00",
    })
    locations.mockReset()
    staff.mockReset()
    discounts.mockReset()
    activity.mockReset()
    save.mockReset()
    reset.mockReset()
  })

  it("asks for the workshop password when nobody is signed in", async () => {
    session.mockRejectedValue(
      new axios.AxiosError("denied", "401", undefined, undefined, {
        status: 401,
        statusText: "Unauthorized",
        headers: {},
        config: { headers: new axios.AxiosHeaders() },
        data: { detail: "Sign in required." },
      }),
    )
    renderSettings()
    expect(await screen.findByRole("button", { name: "Sign in" })).toBeTruthy()
  })

  it("does not show the sign-in form in local demo mode", async () => {
    demo.mockResolvedValue(true)
    session.mockResolvedValue(owner)
    business.mockResolvedValue({
      trade_name: "Keane Workshop",
      legal_name: "Keane Workshop LLP",
      gstin: "32ABCDE1234F1Z5",
      phone: "9847012345",
      email: "accounts@keane.example",
      address: "12 Market Road, Kochi",
      logo: null,
      short_code: "KW",
      home_state: "Kerala",
      gst_filing: "Monthly",
      ca_name: "",
      ca_email: "",
    })
    locations.mockResolvedValue([])
    suppliers.mockResolvedValue([])
    staff.mockResolvedValue([])
    discounts.mockResolvedValue({
      owner_percent: "15.00",
      manager_percent: "10.00",
      counter_percent: "5.00",
      accounts_percent: "0.00",
    })
    activity.mockResolvedValue([])
    renderSettings()
    expect(await screen.findByDisplayValue("Keane Workshop")).toBeTruthy()
    expect(screen.queryByRole("button", { name: "Sign in" })).toBeNull()
  })

  it("shows only suppliers to a manager", async () => {
    session.mockResolvedValue({
      ...owner,
      id: 2,
      name: "Mina",
      mobile: "9000000402",
      role: "manager",
      discount_cap: "10.00",
      actions: ["suppliers"],
      capabilities: {
        ...owner.capabilities,
        manage_staff: false,
        manage_business: false,
        manage_locations: false,
      },
    })
    suppliers.mockResolvedValue([])
    renderSettings()
    expect(await screen.findByRole("heading", { name: /Suppliers/ })).toBeTruthy()
    expect(screen.queryByRole("button", { name: /Business details/ })).toBeNull()
    expect(screen.queryByRole("button", { name: "Run setup wizard" })).toBeNull()
    expect(screen.queryByRole("link", { name: "Monthly expenses" })).toBeNull()
    expect(screen.queryByRole("heading", { name: "Billing rules" })).toBeNull()
  })

  it("saves billing rules for the owner", async () => {
    session.mockResolvedValue(owner)
    business.mockResolvedValue({
      trade_name: "Keane Workshop",
      legal_name: "Keane Workshop LLP",
      gstin: "32ABCDE1234F1Z5",
      phone: "9847012345",
      email: "accounts@keane.example",
      address: "12 Market Road, Kochi",
      logo: null,
      short_code: "KW",
      home_state: "Kerala",
      gst_filing: "Monthly",
      ca_name: "",
      ca_email: "",
    })
    locations.mockResolvedValue([])
    suppliers.mockResolvedValue([])
    staff.mockResolvedValue([])
    discounts.mockResolvedValue({
      owner_percent: "15.00",
      manager_percent: "10.00",
      counter_percent: "5.00",
      accounts_percent: "0.00",
    })
    activity.mockResolvedValue([])
    saveRules.mockResolvedValue({
      bill_prefix: "KT/",
      next_bill_number: 7,
      next_bill_label: "KT/0007",
      bill_footer: "Keep this bill for warranty claims.",
      owner_percent: "12.00",
      manager_percent: "8.00",
      counter_percent: "4.00",
      message: "Billing rules saved.",
    })
    renderSettings()
    const prefix = await screen.findByDisplayValue("INV/26-27/")
    await userEvent.clear(prefix)
    await userEvent.type(prefix, "KT/")
    const footer = screen.getByPlaceholderText("e.g. Goods once sold will not be taken back")
    await userEvent.type(footer, "Keep this bill for warranty claims.")
    await userEvent.click(screen.getByRole("button", { name: "Save billing rules" }))
    expect(await screen.findByText("Billing rules saved.")).toBeTruthy()
    expect(saveRules).toHaveBeenCalled()
  })

  it("shows the four owner tabs and keeps stores complete after stock is sold", async () => {
    session.mockResolvedValue(owner)
    business.mockResolvedValue({
      trade_name: "Keane Workshop",
      legal_name: "Keane Workshop LLP",
      gstin: "32ABCDE1234F1Z5",
      phone: "9847012345",
      email: "accounts@keane.example",
      address: "12 Market Road, Kochi",
      logo: null,
      short_code: "KW",
      home_state: "Kerala",
      gst_filing: "Monthly",
      ca_name: "",
      ca_email: "",
    })
    locations.mockResolvedValue([
      {
        id: 1,
        code: "SHOP",
        name: "Shop",
        location_type: "store",
        is_active: true,
        is_main: true,
        address: "",
        distance_km: null,
        supplies_location_id: null,
        supplies_name: null,
        rent: 8000,
        power: 2000,
        staff: 0,
        other: 0,
        tyre_count: 0,
        stock_value: 0,
        lots_recorded: true,
      },
    ])
    suppliers.mockResolvedValue([
      {
        id: 4,
        name: "Settings Depot",
        gstin: "32ABCDE1234F1Z5",
        contact: "",
        phone: "",
        email: "",
        credit_days: 30,
        brands: ["MRF"],
        home_state: "Kerala",
      },
    ])
    staff.mockResolvedValue([
      {
        id: 1,
        name: "Settings Owner",
        mobile: "9000000401",
        email: null,
        role: "owner",
        all_locations: true,
        location_ids: [],
        is_active: true,
        must_change_password: false,
      },
      {
        id: 8,
        name: "Ravi",
        mobile: "9000000403",
        email: null,
        role: "counter",
        all_locations: true,
        location_ids: [],
        is_active: false,
        must_change_password: false,
      },
    ])
    discounts.mockResolvedValue({
      owner_percent: "15.00",
      manager_percent: "10.00",
      counter_percent: "5.00",
      accounts_percent: "0.00",
    })
    activity.mockResolvedValue([])
    renderSettings()
    expect(await screen.findByRole("button", { name: /Business details/ })).toBeTruthy()
    expect(screen.getByRole("button", { name: /Stores & godowns/ })).toBeTruthy()
    expect(screen.getByRole("button", { name: /Suppliers/ })).toBeTruthy()
    expect(screen.getByRole("button", { name: /Staff & roles/ })).toBeTruthy()
    expect(screen.getByRole("link", { name: "Monthly expenses" }).getAttribute("href")).toBe("/setup")
    expect(screen.queryByText(/Setup \d of 4 done/)).toBeNull()
    expect(screen.getByRole("heading", { name: /Business details/ })).toBeTruthy()
    expect(screen.getByRole("heading", { name: /GST filing and your CA/ })).toBeTruthy()
    expect(screen.getByRole("heading", { name: "Billing rules" })).toBeTruthy()
    expect(screen.getByDisplayValue("INV/26-27/")).toBeTruthy()
    expect(screen.getByText("Next bill: INV/26-27/0001")).toBeTruthy()
    expect(screen.getByRole("button", { name: "Save billing rules" })).toBeTruthy()

    await userEvent.click(screen.getByRole("button", { name: /Stores & godowns/ }))
    const stores = await screen.findByRole("heading", { name: /Stores and godowns/ })
    const table = stores.closest("section")?.querySelector("table")
    expect(table).toBeTruthy()
    expect(within(table as HTMLTableElement).getByText("All locations")).toBeTruthy()
    expect(within(table as HTMLTableElement).getAllByText("—").length).toBeGreaterThan(0)

    await userEvent.click(screen.getByRole("button", { name: /Suppliers/ }))
    expect(await screen.findByText("Settings Depot")).toBeTruthy()

    await userEvent.click(screen.getByRole("button", { name: /Staff & roles/ }))
    expect(await screen.findByRole("heading", { name: /What each role can do/ })).toBeTruthy()
    expect(screen.getByText("5%")).toBeTruthy()
    expect(screen.getByRole("button", { name: "Reset password" })).toBeTruthy()
    reset.mockResolvedValue({
      id: 8,
      name: "Ravi",
      mobile: "9000000403",
      email: null,
      role: "counter",
      all_locations: true,
      location_ids: [],
      is_active: false,
      must_change_password: true,
      temporary_password: "temp-pass",
    })
    await userEvent.click(screen.getByRole("button", { name: "Reset password" }))
    expect(await screen.findByText("temp-pass")).toBeTruthy()
  })

  it("shows holding cost per tyre and saves business details", async () => {
    session.mockResolvedValue(owner)
    business.mockResolvedValue({
      trade_name: "Keane Workshop",
      legal_name: "Keane Workshop LLP",
      gstin: "32ABCDE1234F1Z5",
      phone: "9847012345",
      email: "",
      address: "12 Market Road, Kochi",
      logo: null,
      short_code: "KW",
      home_state: "Kerala",
      gst_filing: "Monthly",
      ca_name: "",
      ca_email: "",
    })
    locations.mockResolvedValue([
      {
        id: 1,
        code: "SHOP",
        name: "Shop",
        location_type: "store",
        is_active: true,
        is_main: true,
        address: "",
        distance_km: null,
        supplies_location_id: null,
        supplies_name: null,
        rent: 6000,
        power: 2000,
        staff: 0,
        other: 0,
        tyre_count: 4,
        stock_value: 16000,
        lots_recorded: true,
      },
    ])
    suppliers.mockResolvedValue([])
    staff.mockResolvedValue([
      {
        id: 1,
        name: "Settings Owner",
        mobile: "9000000401",
        email: null,
        role: "owner",
        all_locations: true,
        location_ids: [],
        is_active: true,
        must_change_password: false,
      },
    ])
    discounts.mockResolvedValue({
      owner_percent: "15.00",
      manager_percent: "10.00",
      counter_percent: "5.00",
      accounts_percent: "0.00",
    })
    activity.mockResolvedValue([])
    save.mockResolvedValue({
      trade_name: "Keane Tyres",
      legal_name: "Keane Workshop LLP",
      gstin: "32ABCDE1234F1Z5",
      phone: "9847012345",
      email: "",
      address: "12 Market Road, Kochi",
      logo: null,
      short_code: "KT",
      home_state: "Kerala",
      gst_filing: "Monthly",
      ca_name: "",
      ca_email: "",
      message: "Business details saved.",
    })
    renderSettings()
    expect(await screen.findByText("Setup 2 of 4 done")).toBeTruthy()
    await userEvent.click(screen.getByRole("button", { name: "Do it now" }))
    expect(await screen.findByText("No suppliers yet.")).toBeTruthy()
    await userEvent.click(screen.getByRole("button", { name: /Stores & godowns/ }))
    expect((await screen.findAllByText("₹2,000")).length).toBe(2)
    await userEvent.click(screen.getByRole("button", { name: /Business details/ }))
    const trade = await screen.findByDisplayValue("Keane Workshop")
    await userEvent.clear(trade)
    await userEvent.type(trade, "Keane Tyres")
    await userEvent.click(screen.getByRole("button", { name: "Save business details" }))
    expect(await screen.findByText("Business details saved.")).toBeTruthy()
    expect(save).toHaveBeenCalled()
  })
})
