import { render, screen } from "@testing-library/react"
import userEvent from "@testing-library/user-event"
import { beforeEach, describe, expect, it, vi } from "vitest"
import { fetchOpeningStock, saveOpeningStock } from "../../services/orders"
import { OpeningStockDialog } from "./OpeningStockDialog"

vi.mock("../../services/orders", () => ({
  fetchOpeningStock: vi.fn(),
  saveOpeningStock: vi.fn(),
}))

const load = vi.mocked(fetchOpeningStock)
const save = vi.mocked(saveOpeningStock)

const location = {
  id: 1,
  code: "SHOP",
  name: "Shop",
  location_type: "store" as const,
  is_active: true,
  is_main: true,
  address: "",
  distance_km: null,
  supplies_location_id: null,
  supplies_name: null,
  rent: 0,
  power: 0,
  staff: 0,
  other: 0,
}

function sheet() {
  return {
    location_id: 1,
    location_name: "Shop",
    location_quantity: 2,
    location_value: 8000,
    stock_quantity: 2,
    stock_value: 8000,
    brands: [
      { code: "MRF", name: "MRF" },
      { code: "APL", name: "Apollo" },
      { code: "CEAT", name: "CEAT" },
    ],
    products: [
      {
        product_id: 9,
        brand_code: "MRF",
        brand_name: "MRF",
        size: "185/65 R15",
        pattern: "ZLX",
        load_index: 88,
        speed_rating: "H",
        here_now: 2,
        selling_price: 6500,
        suggested_cost: 4500,
      },
      {
        product_id: 10,
        brand_code: "APL",
        brand_name: "Apollo",
        size: "195/65 R15",
        pattern: "Amazer",
        load_index: 91,
        speed_rating: "H",
        here_now: 0,
        selling_price: 7200,
        suggested_cost: 4800,
      },
    ],
  }
}

describe("Opening stock", () => {
  beforeEach(() => {
    sessionStorage.clear()
    load.mockReset()
    save.mockReset()
    load.mockResolvedValue(sheet())
    save.mockResolvedValue({ ...sheet(), message: "2 tyres added to Shop · ₹9000 at cost." })
  })

  it("renders the location sheet and filters products by catalogue brand", async () => {
    render(<OpeningStockDialog location={location} onClose={() => undefined} onSaved={() => undefined} />)
    expect(await screen.findByText("Opening stock")).toBeTruthy()
    expect(screen.getByRole("heading", { name: "Shop" })).toBeTruthy()
    expect(screen.getByText(/Cost is the landing cost from the price list/)).toBeTruthy()
    expect(screen.getByText("Nothing entered yet")).toBeTruthy()
    expect(screen.getByRole("columnheader", { name: "Size" })).toBeTruthy()
    expect(screen.getByRole("columnheader", { name: "Pattern" })).toBeTruthy()
    expect(screen.getByRole("columnheader", { name: "Here now" })).toBeTruthy()
    expect(screen.getByRole("columnheader", { name: "Add qty" })).toBeTruthy()
    expect(screen.getByRole("columnheader", { name: "Cost per tyre (ex-GST)" })).toBeTruthy()
    expect(screen.getByRole("columnheader", { name: "DOT" })).toBeTruthy()
    expect(screen.getByText("ZLX")).toBeTruthy()
    expect(screen.getByText("2")).toBeTruthy()
    expect((screen.getByLabelText("Cost per tyre 185/65 R15 ZLX") as HTMLInputElement).value).toBe("4500")
    expect(screen.queryByText("Amazer")).toBeNull()
    expect(screen.queryByText("₹6,500")).toBeNull()
    const brand = screen.getByLabelText("Brand") as HTMLSelectElement
    expect([...brand.options].map((option) => option.text)).toEqual(["MRF", "Apollo", "CEAT"])
    await userEvent.setup().selectOptions(brand, "APL")
    expect(screen.getByText("Amazer")).toBeTruthy()
    expect(screen.queryByText("ZLX")).toBeNull()
    expect(screen.getByText("·")).toBeTruthy()
    await userEvent.setup().selectOptions(brand, "CEAT")
    expect(screen.getByText("No products for this brand.")).toBeTruthy()
  })

  it("keeps quantity, cost, and DOT when the brand changes and saves every brand together", async () => {
    const user = userEvent.setup()
    const onSaved = vi.fn()
    const onClose = vi.fn()
    render(<OpeningStockDialog location={location} onClose={onClose} onSaved={onSaved} />)
    const qty = await screen.findByLabelText("Add qty 185/65 R15 ZLX")
    await user.type(qty, "2")
    const cost = screen.getByLabelText("Cost per tyre 185/65 R15 ZLX")
    await user.clear(cost)
    await user.type(cost, "4100")
    await user.type(screen.getByLabelText("DOT 185/65 R15 ZLX"), "38/26")
    expect(screen.getByText("1 sizes · 2 tyres ready to save")).toBeTruthy()
    await user.selectOptions(screen.getByLabelText("Brand"), "APL")
    expect((screen.getByLabelText("Brand") as HTMLSelectElement).selectedOptions[0].text).toContain("Apollo")
    await user.type(screen.getByLabelText("Add qty 195/65 R15 Amazer"), "3")
    await user.type(screen.getByLabelText("DOT 195/65 R15 Amazer"), "40/26")
    await user.selectOptions(screen.getByLabelText("Brand"), "MRF")
    expect((screen.getByLabelText("Add qty 185/65 R15 ZLX") as HTMLInputElement).value).toBe("2")
    expect((screen.getByLabelText("Cost per tyre 185/65 R15 ZLX") as HTMLInputElement).value).toBe("4100")
    expect((screen.getByLabelText("DOT 185/65 R15 ZLX") as HTMLInputElement).value).toBe("38/26")
    expect(screen.getByRole("option", { name: "MRF (1 sizes entered)" })).toBeTruthy()
    await user.click(screen.getByRole("button", { name: "Save to Shop" }))
    expect(save).toHaveBeenCalledTimes(1)
    const payload = save.mock.calls[0][1]
    expect(payload.lines).toEqual([
      { product_id: 9, quantity: 2, unit_cost: 4100, dot: "38/26" },
      { product_id: 10, quantity: 3, unit_cost: 4800, dot: "40/26" },
    ])
    expect(JSON.stringify(payload)).not.toContain("selling_price")
    expect(onSaved).toHaveBeenCalled()
    expect(onClose).toHaveBeenCalled()
  })

  it("rejects a negative quantity, a decimal quantity, and a bad DOT without saving", async () => {
    const user = userEvent.setup()
    render(<OpeningStockDialog location={location} onClose={() => undefined} onSaved={() => undefined} />)
    const qty = await screen.findByLabelText("Add qty 185/65 R15 ZLX")
    await user.type(qty, "-2")
    await user.click(screen.getByRole("button", { name: "Save to Shop" }))
    expect(await screen.findByText(/whole number/)).toBeTruthy()
    expect(save).not.toHaveBeenCalled()
    await user.clear(qty)
    await user.type(qty, "1.5")
    await user.click(screen.getByRole("button", { name: "Save to Shop" }))
    expect(save).not.toHaveBeenCalled()
    await user.clear(qty)
    await user.type(qty, "2")
    await user.type(screen.getByLabelText("DOT 185/65 R15 ZLX"), "99/26")
    await user.click(screen.getByRole("button", { name: "Save to Shop" }))
    expect(await screen.findByText(/DOT should be week\/year/)).toBeTruthy()
    expect(save).not.toHaveBeenCalled()
  })

  it("does not save zero quantities and keeps typed values after a failed save", async () => {
    const user = userEvent.setup()
    save.mockRejectedValueOnce(new Error("timeout"))
    const first = render(<OpeningStockDialog location={location} onClose={() => undefined} onSaved={() => undefined} />)
    await screen.findByLabelText("Add qty 185/65 R15 ZLX")
    await user.click(screen.getByRole("button", { name: "Save to Shop" }))
    expect(await screen.findByText("Type a quantity against at least one size.")).toBeTruthy()
    expect(save).not.toHaveBeenCalled()
    await user.type(screen.getByLabelText("Add qty 185/65 R15 ZLX"), "2")
    await user.click(screen.getByRole("button", { name: "Save to Shop" }))
    expect(await screen.findByText("Opening stock could not be saved.")).toBeTruthy()
    expect((screen.getByLabelText("Add qty 185/65 R15 ZLX") as HTMLInputElement).value).toBe("2")
    first.unmount()
    render(<OpeningStockDialog location={location} onClose={() => undefined} onSaved={() => undefined} />)
    expect((await screen.findByLabelText("Add qty 185/65 R15 ZLX") as HTMLInputElement).value).toBe("2")
    expect((screen.getByLabelText("Cost per tyre 185/65 R15 ZLX") as HTMLInputElement).value).toBe("4500")
    await user.click(screen.getByRole("button", { name: "Save to Shop" }))
    expect(save).toHaveBeenCalledTimes(2)
    expect(save.mock.calls[0][1].idempotency_key).toBe(save.mock.calls[1][1].idempotency_key)
    expect(save.mock.calls[1][1].lines.every((line) => line.quantity > 0)).toBe(true)
  })
})
