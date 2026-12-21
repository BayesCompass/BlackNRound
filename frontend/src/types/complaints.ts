export type ComplaintItem = {
  id: number
  date: string
  customer: string
  phone: string | null
  vehicle: string
  brand_code: string
  size: string
  pattern: string | null
  sales_bill_id: number | null
  sales_bill_line_id: number | null
  invoice_number: string | null
  reason: string
  note: string
  status: string
  resolution: string
  resolved_on: string | null
}

export type ComplaintBoard = {
  open: number
  sent_to_brand: number
  resolved: number
  sales_recorded: boolean
  brands: { code: string; name: string }[]
  sizes: string[]
  rates: {
    brand_code: string
    brand_name: string
    complaints: number
    tyres_sold: number
    per_100: number | null
  }[]
  items: ComplaintItem[]
  total?: number
}
