import { describe, expect, it } from "vitest"
import { fileNotice, percent, productsInSize, readPriceCsv, rupees } from "./productsView"
import type { ProductItem } from "../../types/products"

function product(partial: Partial<ProductItem>): ProductItem {
  return {
    id: 1,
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
    ...partial,
  }
}

describe("product price formatting", () => {
  it("rounds rupees and percents the way the price grid does", () => {
    expect(rupees(4500.4)).toBe("₹4,500")
    expect(rupees(-20)).toBe("−₹20")
    expect(percent(0.125)).toBe("12.5%")
    expect(fileNotice()).toContain("edited in the table")
    expect(fileNotice()).not.toContain("demo")
  })

  it("orders a size by true margin and leaves other sizes out", () => {
    const rows = productsInSize(
      [
        product({ id: 1, cost: { bill: 1, after: 0, true_nlc: 1, on_amount: 0, off_amount: 0, margin_today: 1, true_margin: 100, margin_today_pct: 0, true_margin_pct: 0, discount_pct: 0, on_parts: [], off_parts: [] } }),
        product({ id: 2, size: "205/55 R16" }),
        product({ id: 3, brand_code: "CEAT", cost: { bill: 1, after: 0, true_nlc: 1, on_amount: 0, off_amount: 0, margin_today: 1, true_margin: 400, margin_today_pct: 0, true_margin_pct: 0, discount_pct: 0, on_parts: [], off_parts: [] } }),
      ],
      "185/65 R15",
    )
    expect(rows.map((row) => row.id)).toEqual([3, 1])
  })

  it("rejects a price CSV when any row is incomplete", () => {
    const parsed = readPriceCsv("Size,Pattern,Invoice,RSP,Selling price\n185/65 R15,ZLX,5200,7200,6600\n205/55 R16,Primacy,bad,7200,6600\n")
    expect(parsed.rows).toEqual([])
    expect(parsed.error).toContain("every row")
  })
})
