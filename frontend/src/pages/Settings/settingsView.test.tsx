import { render, screen } from "@testing-library/react"
import axios from "axios"
import { MemoryRouter } from "react-router"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { fetchSession, fetchSuppliers } from "../../services/settings"
import { SettingsPage } from "./SettingsPage"

vi.mock("../../services/settings", () => ({
  fetchSession: vi.fn(),
  fetchBusiness: vi.fn(),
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
}))

const session = vi.mocked(fetchSession)
const suppliers = vi.mocked(fetchSuppliers)

describe("Settings tab", () => {
  beforeEach(() => {
    session.mockReset()
    suppliers.mockReset()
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
    render(
      <MemoryRouter>
        <SettingsPage />
      </MemoryRouter>,
    )
    expect(await screen.findByRole("button", { name: "Sign in" })).toBeTruthy()
  })

  it("shows only suppliers to a manager", async () => {
    session.mockResolvedValue({
      id: 2,
      name: "Mina",
      mobile: "9000000402",
      role: "manager",
      must_change_password: false,
      all_locations: true,
      location_ids: [],
      discount_cap: "10.00",
      modules: ["dashboard", "settings"],
      actions: ["suppliers"],
      capabilities: {
        analytics_scope: "full",
        see_cost: true,
        see_margin: true,
        see_supplier_bills: true,
        change_prices: true,
        give_discount: true,
        manage_staff: false,
        manage_business: false,
        manage_locations: false,
        manage_suppliers: true,
      },
    })
    suppliers.mockResolvedValue([])
    render(
      <MemoryRouter>
        <SettingsPage />
      </MemoryRouter>,
    )
    expect(await screen.findByRole("heading", { name: /Suppliers/ })).toBeTruthy()
    expect(screen.queryByRole("button", { name: /Business details/ })).toBeNull()
    expect(screen.queryByRole("button", { name: "Run setup wizard" })).toBeNull()
  })
})
