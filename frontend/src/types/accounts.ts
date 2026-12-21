export type GstPeriod = {
  key: string
  name: string
  open: boolean
  from?: string
  to?: string
}

export type GstSummary = {
  filing: "Monthly" | "Quarterly"
  ca_name: string
  ca_email: string
  periods: GstPeriod[]
  period: GstPeriod
  gstr1: {
    due_label: string
    when: string
    overdue: boolean
    b2b_count: number
    b2b_taxable: string
    b2b_gst: string
    b2c_count: number
    b2c_taxable: string
    b2c_gst: string
    hsn_count: number
    bills_used: number
    cancelled: number
    taxable: string
    gst: string
  }
  gstr3b: {
    due_label: string
    when: string
    overdue: boolean
    collected: string
    purchases: string
    net: string
    credit: boolean
    cgst: string
    sgst: string
    igst: string
    pmt_paid: string | null
    balance: string | null
  }
  pmt06: {
    period: string
    due_label: string
    when: string
    overdue: boolean
    amount: string | null
  }[]
  b2b: {
    number: string
    date_label: string
    buyer: string
    gstin: string
    taxable: string
    gst: string
    rates: string
    cgst: string
    sgst: string
    igst: string
  }[]
  b2b_count: number
  b2b_taxable?: string
  b2b_gst?: string
  b2c: {
    rate: string
    taxable: string
    cgst: string
    sgst: string
    gst: string
  }[]
  b2c_count: number
  series: {
    series: string
    kind: string
    first: string
    last: string
    count: number
    cancelled: number
  }[]
  hsn: {
    hsn: string
    description: string
    unit: string
    quantity: string
    taxable: string
    rate: string
    tax: string
  }[]
  itc: {
    supplier: string
    gstin: string
    gstin_missing: boolean
    claimable: boolean
    count: number
    taxable: string
    gst: string
  }[]
  itc_totals: { count: number; taxable: string; gst: string }
  itc_breakdown: {
    eligible_purchase_gst: string
    non_claimable_gst: string
    credit_note_reversals: string
    net_claimable_itc: string
    warnings: string[]
  }
  credit_notes: {
    id: number
    supplier: string
    reference: string
    reason: string
    note_date: string
    taxable: string
    gst: string
    reversed: boolean
    detail: string
  }[]
  net: {
    collected_cgst: string
    collected_sgst: string
    collected_igst: string
    collected: string
    purchase_cgst: string
    purchase_sgst: string
    purchase_igst: string
    purchases: string
    payable_cgst: string
    payable_sgst: string
    payable_igst: string
    payable: string
  }
}
