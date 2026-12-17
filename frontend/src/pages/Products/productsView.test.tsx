import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { MemoryRouter } from "react-router"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { ProductsPage } from "./ProductsPage"
import { createProduct, fetchCatalogue } from "../../services/products"
import type { Catalogue } from "../../types/products"

vi.mock("../../services/products", () => ({
  fetchCatalogue: vi.fn(),
  createProduct: vi.fn(),
  updatePrices: vi.fn(),
  saveDiscounts: vi.fn(),
  addProductDiscount: vi.fn(),
  removeProductDiscount: vi.fn(),
  createScheme: vi.fn(),
  updateGst: vi.fn(),
  saveServices: vi.fn(),
}))

const load = vi.mocked(fetchCatalogue)
const create = vi.mocked(createProduct)

function catalogue(partial: Partial<Catalogue> = {}): Catalogue {
  return {
    can_change_prices: true,
    can_edit_gst: true,
    see_cost: true,
    see_margin: true,
    brands: [{ code: "MRF", name: "MRF", color: "#579bfc", tread: "", warranty_years: 0, claimed_km: 0, line_name: "" }],
    sizes: [],
    gst: [
      { code: "car", name: "Car / SUV tyres", hsn: "4011 10", rate: 18, effective_from: "22 Sep 2025", is_service: false, product_count: 0 },
      { code: "svc", name: "Services: alignment, balancing, fitment, repair", hsn: "998714", rate: 18, effective_from: "22 Sep 2025", is_service: true, product_count: 0 },
    ],
    gst_history: [],
    products: [],
    discounts: [],
    versions: [],
    schemes: [],
    services: [{ name: "Balancing", unit: "per wheel", by_class: false, flat_price: 60, hatch: 0, sedan: 0, muv: 0, suv: 0 }],
    free_rule: { min_tyres: 4, follow_up_days: 30, services: ["Alignment", "Balancing"] },
    running_schemes: 0,
    ...partial,
  }
}

describe("Products page", () => {
  beforeEach(() => {
    load.mockReset()
    create.mockReset()
  })

  it("shows an empty price grid and saves a typed product", async () => {
    const user = userEvent.setup()
    load.mockResolvedValue(catalogue())
    create.mockResolvedValue(
      catalogue({
        sizes: [{ label: "185/65 R15", required_load: 88, required_speed: "H" }],
        products: [
          {
            id: 7,
            brand_code: "MRF",
            brand_name: "MRF",
            color: "#579bfc",
            size: "185/65 R15",
            pattern: "ZLX",
            load_index: 88,
            speed_rating: "H",
            required_load: 88,
            required_speed: "H",
            below: false,
            gst_code: "car",
            gst_name: "Car / SUV tyres",
            hsn: "4011 10",
            gst_rate: 18,
            selling: 6500,
            mrp_incl: 8260,
            selling_incl: 7670,
            added_by_shop: true,
            stock: 0,
            sold_90: 0,
            invoice: 5000,
            rsp: 7000,
            incentive: 0,
            incentive_on_bill: false,
          },
        ],
        message: "Added MRF ZLX 185/65 R15. It now shows in the Price grid and Billing.",
      }),
    )
    render(
      <MemoryRouter>
        <ProductsPage />
      </MemoryRouter>,
    )
    expect(await screen.findByRole("heading", { name: /Price grid/ })).toBeTruthy()
    expect(screen.getByText(/No products in this size yet/)).toBeTruthy()
    await user.click(screen.getByRole("button", { name: /Products/ }))
    await user.click(screen.getByRole("button", { name: "+ Add product" }))
    await user.type(screen.getByPlaceholderText("185/65 R15"), "185/65 R15")
    await user.type(screen.getByPlaceholderText("e.g. ZLX"), "ZLX")
    await user.type(screen.getByPlaceholderText("88"), "88")
    await user.type(document.getElementById("ap-inv") as HTMLElement, "5000")
    await user.type(document.getElementById("ap-rsp") as HTMLElement, "7000")
    await user.type(document.getElementById("ap-mop") as HTMLElement, "6500")
    await user.click(screen.getByRole("button", { name: "Save product" }))
    expect(create).toHaveBeenCalledWith(expect.objectContaining({ pattern: "ZLX", size: "185/65 R15", invoice: 5000 }))
    expect(await screen.findByText(/Added MRF ZLX/)).toBeTruthy()
  })

  it("hides invoice and margin from a role that cannot see cost", async () => {
    load.mockResolvedValue(
      catalogue({
        can_change_prices: false,
        can_edit_gst: true,
        see_cost: false,
        see_margin: false,
        sizes: [{ label: "185/65 R15", required_load: 88, required_speed: "H" }],
        products: [
          {
            id: 7,
            brand_code: "MRF",
            brand_name: "MRF",
            color: "#579bfc",
            size: "185/65 R15",
            pattern: "ZLX",
            load_index: 88,
            speed_rating: "H",
            required_load: 88,
            required_speed: "H",
            below: false,
            gst_code: "car",
            gst_name: "Car / SUV tyres",
            hsn: "4011 10",
            gst_rate: 18,
            selling: 6500,
            mrp_incl: 8260,
            selling_incl: 7670,
            added_by_shop: true,
            stock: 0,
            sold_90: 0,
          },
        ],
      }),
    )
    render(
      <MemoryRouter>
        <ProductsPage />
      </MemoryRouter>,
    )
    expect(await screen.findByText("ZLX · 88H")).toBeTruthy()
    expect(screen.queryByRole("columnheader", { name: "Invoice" })).toBeNull()
    expect(screen.queryByRole("columnheader", { name: "True margin" })).toBeNull()
    expect(screen.getByRole("columnheader", { name: "Selling price" })).toBeTruthy()
    expect(screen.queryByRole("button", { name: "+ Add product" })).toBeNull()
    await userEvent.setup().click(screen.getByRole("button", { name: /GST rates/ }))
    expect(screen.getAllByRole("button", { name: "Change" }).length).toBeGreaterThan(0)
  })
})
