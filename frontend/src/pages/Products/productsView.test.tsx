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
  savePriceList: vi.fn(),
  updateProductDiscount: vi.fn(),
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
    price_changes: [],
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

  it("opens all five tabs, searches the catalogue, and shows a real price-list change", async () => {
    const user = userEvent.setup()
    load.mockResolvedValue(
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
            selling: 6600,
            mrp_incl: 8496,
            selling_incl: 7788,
            added_by_shop: true,
            stock: 2,
            sold_90: 2,
            invoice: 5200,
            rsp: 7200,
            incentive: 0,
            incentive_on_bill: false,
          },
          {
            id: 8,
            brand_code: "CEAT",
            brand_name: "CEAT",
            color: "#fdab3d",
            size: "195/65 R15",
            pattern: "Secura",
            load_index: 91,
            speed_rating: "H",
            required_load: 91,
            required_speed: "H",
            below: false,
            gst_code: "car",
            gst_name: "Car / SUV tyres",
            hsn: "4011 10",
            gst_rate: 18,
            selling: 7000,
            mrp_incl: 8850,
            selling_incl: 8260,
            added_by_shop: true,
            stock: 0,
            sold_90: 0,
            invoice: 5400,
            rsp: 7500,
          },
        ],
        versions: [
          { brand_code: "MRF", version: 1, effective_on: "2026-12-01", file_name: "Entered in the shop", approved_by: "Owner", current: false, months_old: 0, old: false },
          { brand_code: "MRF", version: 2, effective_on: "2026-12-18", file_name: "mrf.csv", approved_by: "Owner", current: true, months_old: 0, old: false },
        ],
        price_changes: [
          {
            brand_code: "MRF",
            from_version: 1,
            to_version: 2,
            effective_on: "2026-12-18",
            rows: [{ size: "185/65 R15", pattern: "ZLX", old_invoice: 5000, new_invoice: 5200, change_pct: 0.04, old_rsp: 7000, new_rsp: 7200 }],
          },
        ],
        schemes: [
          {
            id: 3,
            brand_code: "MRF",
            brand_name: "MRF",
            name: "Diwali volume push",
            starts_on: "2026-11-01",
            ends_on: "2026-12-31",
            period: "1 Nov 2026 – 31 Dec 2026",
            period_kind: "quarter",
            target_type: "Tyres",
            target: 300,
            benefit_type: "₹/tyre",
            benefit_value: 120,
            gift: "",
            last_year_achieved: 0,
            last_year_target: 0,
            received: 0,
            achieved: 4,
            progress: 4 / 300,
            remaining: 296,
            days_left: 13,
            closed: false,
            hit: false,
            on_pace: 0.2,
            if_hit: 36000,
            earned: 0,
            to_come: 0,
          },
        ],
        running_schemes: 1,
      }),
    )
    render(
      <MemoryRouter>
        <ProductsPage />
      </MemoryRouter>,
    )
    expect(await screen.findByRole("heading", { name: /Price grid/ })).toBeTruthy()
    expect(screen.getByText("2 sold 90 d")).toBeTruthy()
    await user.click(screen.getByRole("button", { name: /Price lists/ }))
    expect(screen.getByText("What changed: v1 → v2")).toBeTruthy()
    expect(screen.getByText("₹5,000")).toBeTruthy()
    expect(screen.queryByText(/This demo shows/)).toBeNull()
    await user.click(screen.getByRole("button", { name: /Schemes/ }))
    expect(screen.getByText("Diwali volume push")).toBeTruthy()
    expect(screen.getByText("296 tyres")).toBeTruthy()
    await user.click(screen.getByRole("button", { name: /Products/ }))
    expect(screen.getByText("MRF ZLX")).toBeTruthy()
    expect(screen.getByText("CEAT Secura")).toBeTruthy()
    expect(screen.getAllByText("Not available").length).toBeGreaterThan(0)
    await user.type(screen.getByLabelText("Search"), "Secura")
    expect(screen.queryByText("MRF ZLX")).toBeNull()
    expect(screen.getByText("CEAT Secura")).toBeTruthy()
    await user.click(screen.getByRole("button", { name: /GST rates/ }))
    expect(screen.getByRole("heading", { name: /GST rates/ })).toBeTruthy()
  })

  it("does not call two saved versions a single version", async () => {
    const user = userEvent.setup()
    load.mockResolvedValue(
      catalogue({
        see_cost: false,
        can_change_prices: false,
        versions: [
          { brand_code: "MRF", version: 1, effective_on: "2026-12-01", file_name: "Entered in the shop", approved_by: "Owner", current: false, months_old: 0, old: false },
          { brand_code: "MRF", version: 2, effective_on: "2026-12-18", file_name: "mrf.csv", approved_by: "Owner", current: true, months_old: 0, old: false },
        ],
        price_changes: [],
      }),
    )
    render(
      <MemoryRouter>
        <ProductsPage />
      </MemoryRouter>,
    )
    await user.click(await screen.findByRole("button", { name: /Price lists/ }))
    expect(screen.getByText("Invoice and RSP changes are shown to roles that can see cost.")).toBeTruthy()
    expect(screen.queryByText("Only one version so far. The next upload shows old and new prices side by side.")).toBeNull()
  })

  it("shows stored MRP and does not label RSP plus GST as MRP", async () => {
    const user = userEvent.setup()
    load.mockResolvedValue(
      catalogue({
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
            mrp: null,
            mrp_incl: null,
            rsp_incl: 8260,
            selling_incl: 7670,
            added_by_shop: true,
            stock: 0,
            sold_90: 0,
            invoice: 5000,
            rsp: 7000,
          },
          {
            id: 8,
            brand_code: "MRF",
            brand_name: "MRF",
            color: "#579bfc",
            size: "195/65 R15",
            pattern: "ZVTS",
            load_index: 91,
            speed_rating: "V",
            required_load: 91,
            required_speed: "V",
            below: false,
            gst_code: "car",
            gst_name: "Car / SUV tyres",
            hsn: "4011 10",
            gst_rate: 18,
            selling: 7100,
            mrp: 9100,
            mrp_incl: 9100,
            rsp_incl: 8968,
            selling_incl: 8378,
            added_by_shop: true,
            stock: 0,
            sold_90: 0,
            invoice: 5600,
            rsp: 7600,
          },
        ],
      }),
    )
    render(
      <MemoryRouter>
        <ProductsPage />
      </MemoryRouter>,
    )
    await user.click(await screen.findByRole("button", { name: /Products/ }))
    expect(screen.getByText("Not available")).toBeTruthy()
    expect(screen.getByText("₹9,100")).toBeTruthy()
    expect(screen.queryByText("₹8,260")).toBeNull()
    await user.click(screen.getByText("MRF ZLX"))
    expect(screen.getByText("MRP Not available")).toBeTruthy()
    expect(screen.getByText("RSP incl. GST ₹8,260")).toBeTruthy()
    expect(screen.queryByText("MRP ₹8,260")).toBeNull()
  })
})
