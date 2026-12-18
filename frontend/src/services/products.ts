import { api } from "./api"
import type { Catalogue, FreeRule, ServiceItem } from "../types/products"

export async function fetchCatalogue(): Promise<Catalogue> {
  const response = await api.get<Catalogue>("/products/catalogue")
  return response.data
}

export async function createProduct(body: {
  brand_code: string
  size: string
  pattern: string
  load_index: number
  speed_rating: string
  gst_code: string
  sku?: string
  hsn?: string
  extra_load?: boolean
  basic_dealer_price?: number | null
  invoice?: number | null
  rsp?: number | null
  mrp?: number | null
  selling?: number | null
}): Promise<Catalogue> {
  const response = await api.post<Catalogue>("/products", body)
  return response.data
}

export async function updatePrices(
  productId: number,
  body: { invoice?: number; rsp?: number; selling?: number; basic_dealer_price?: number; mrp?: number; incentive?: number; incentive_on_bill?: boolean },
): Promise<Catalogue> {
  const response = await api.patch<Catalogue>(`/products/${productId}/prices`, body)
  return response.data
}

export async function savePriceList(
  brandCode: string,
  body: {
    effective_on: string
    file_name: string
    rows: { product_id: number; invoice?: number | null; rsp?: number | null; selling?: number | null; basic_dealer_price?: number | null; mrp?: number | null }[]
  },
): Promise<Catalogue> {
  const response = await api.post<Catalogue>(`/products/brands/${brandCode}/price-lists`, body)
  return response.data
}

export async function updateProductDiscount(
  discountId: number,
  body: { amount?: number; mode?: string; applies_to?: string },
): Promise<Catalogue> {
  const response = await api.patch<Catalogue>(`/products/discounts/${discountId}`, body)
  return response.data
}

export async function saveDiscounts(
  brandCode: string,
  rows: { id: number; mode: string; value: number; applies_to: string; get_count: number }[],
): Promise<Catalogue> {
  const response = await api.put<Catalogue>(`/products/brands/${brandCode}/discounts`, { rows })
  return response.data
}

export async function addProductDiscount(body: {
  brand_code: string
  name: string
  applies_to: string
  amount: number
  unit: string
  mode: string
  starts_on: string | null
  ends_on: string | null
}): Promise<Catalogue> {
  const response = await api.post<Catalogue>("/products/discounts", body)
  return response.data
}

export async function removeProductDiscount(discountId: number): Promise<Catalogue> {
  const response = await api.delete<Catalogue>(`/products/discounts/${discountId}`)
  return response.data
}

export async function createScheme(body: {
  brand_code: string
  name: string
  starts_on: string
  ends_on: string
  target_type: string
  target: number
  benefit: string
  benefit_value: number
  gift: string
  last_year_achieved: number
}): Promise<Catalogue> {
  const response = await api.post<Catalogue>("/products/schemes", body)
  return response.data
}

export async function updateGst(code: string, body: { rate: number; hsn: string; effective_from: string }): Promise<Catalogue> {
  const response = await api.patch<Catalogue>(`/products/gst/${code}`, body)
  return response.data
}

export async function previewProductImport(file: File): Promise<{
  ready: { line: number; brand_code: string; size: string; pattern: string }[]
  duplicates: { line: number; error: string }[]
  errors: { line: number; error: string }[]
}> {
  const body = new FormData()
  body.append("file", file)
  const response = await api.post("/products/import/preview", body)
  return response.data
}

export async function confirmProductImport(file: File): Promise<Catalogue> {
  const body = new FormData()
  body.append("file", file)
  const response = await api.post<Catalogue>("/products/import", body)
  return response.data
}

export async function saveServices(services: ServiceItem[], freeRule: FreeRule): Promise<Catalogue> {
  const response = await api.put<Catalogue>("/products/services", {
    services: services.map((row) => ({
      name: row.name,
      flat_price: row.flat_price,
      hatch: row.hatch,
      sedan: row.sedan,
      muv: row.muv,
      suv: row.suv,
    })),
    free_rule: freeRule,
  })
  return response.data
}
