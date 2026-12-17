import { render, screen, waitFor } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { MemoryRouter, Route, Routes } from "react-router"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { AuthProvider } from "../../auth/AuthContext"
import { bootstrapOwner, fetchBootstrapStatus, fetchSession, signIn } from "../../services/auth"
import type { SessionUser } from "../../types/auth"
import { LoginPage } from "./LoginPage"

vi.mock("../../services/auth", () => ({
  fetchBootstrapStatus: vi.fn(),
  bootstrapOwner: vi.fn(),
  fetchSession: vi.fn(),
  signIn: vi.fn(),
  signOut: vi.fn(),
  changePassword: vi.fn(),
}))

const status = vi.mocked(fetchBootstrapStatus)
const bootstrap = vi.mocked(bootstrapOwner)
const session = vi.mocked(fetchSession)
const login = vi.mocked(signIn)

const owner: SessionUser = {
  id: 1,
  name: "Workshop owner",
  mobile: "9000000011",
  role: "owner",
  all_locations: true,
  location_ids: [],
  discount_cap: "15.00",
  must_change_password: false,
  modules: ["dashboard", "settings", "products"],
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
}

function renderLogin() {
  return render(
    <MemoryRouter initialEntries={["/login"]}>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/" element={<div>Dashboard home</div>} />
        </Routes>
      </AuthProvider>
    </MemoryRouter>,
  )
}

describe("Login page", () => {
  beforeEach(() => {
    status.mockReset()
    bootstrap.mockReset()
    session.mockReset()
    login.mockReset()
    session.mockRejectedValue({ response: { status: 401 } })
  })

  it("shows create owner when bootstrap is available", async () => {
    status.mockResolvedValue({ available: true })
    renderLogin()
    expect(await screen.findByRole("heading", { name: "Create owner account" })).toBeTruthy()
    expect(screen.getByLabelText("Name")).toBeTruthy()
  })

  it("signs in an existing owner", async () => {
    const user = userEvent.setup()
    status.mockResolvedValue({ available: false })
    session.mockRejectedValueOnce({ response: { status: 401 } }).mockResolvedValue(owner)
    login.mockResolvedValue()
    renderLogin()
    expect(await screen.findByRole("heading", { name: "Sign in" })).toBeTruthy()
    await user.type(screen.getByLabelText("Mobile"), "9000000011")
    await user.type(screen.getByLabelText("Password"), "owner-password-1")
    await user.click(screen.getByRole("button", { name: "Sign in" }))
    await waitFor(() => expect(login).toHaveBeenCalledWith("9000000011", "owner-password-1"))
    expect(await screen.findByText("Dashboard home")).toBeTruthy()
  })

  it("registers the first owner then signs in", async () => {
    const user = userEvent.setup()
    status.mockResolvedValue({ available: true })
    bootstrap.mockResolvedValue(owner)
    session.mockRejectedValueOnce({ response: { status: 401 } }).mockResolvedValue(owner)
    login.mockResolvedValue()
    renderLogin()
    await screen.findByRole("heading", { name: "Create owner account" })
    await user.type(screen.getByLabelText("Name"), "Workshop owner")
    await user.type(screen.getByLabelText("Mobile"), "9000000011")
    await user.type(screen.getByLabelText("Password"), "owner-password-1")
    await user.click(screen.getByRole("button", { name: "Create owner account" }))
    await waitFor(() => expect(bootstrap).toHaveBeenCalled())
    expect(login).toHaveBeenCalled()
  })
})
