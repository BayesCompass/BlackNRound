import { useEffect, useMemo, useRef, useState } from "react"
import { useAuth } from "../../auth/AuthContext"
import { useDocumentTitle } from "../../hooks/useDocumentTitle"
import { PAYMENT_METHODS } from "../../paymentMethods"
import { fetchBill, fetchBilling, fetchBills, fetchCustomerIntelligence, fetchCustomerRecord, fetchPurchaseHistory, lookupCustomer, lookupVehicle, saveBill, saveLostSale, searchCustomers } from "../../services/billing"
import type { BillHistoryItem, BillingBoard, CustomerIntelligence, CustomerLookup, Invoice, PurchaseHistory } from "../../types/billing"
import { PurchaseHistoryPanel } from "./PurchaseHistoryPanel"
import { RecommendationsPanel } from "./RecommendationsPanel"
import { errorMessage } from "../../utils/errors"
import {
  BILL_SERVICES,
  CONDITIONS,
  DISCOUNT_REASONS,
  LOST_REASONS,
  SEGMENTS,
  USES,
  WANTS,
  followUpFreeServices,
  previewTotal,
  rupees,
  serviceLabel,
  shortDate,
  workshopToday,
  type DraftLine,
  type DraftService,
} from "./billingMath"

function words(value: number): string {
  const n = Math.round(value)
  const ones = ["", "One", "Two", "Three", "Four", "Five", "Six", "Seven", "Eight", "Nine", "Ten", "Eleven", "Twelve", "Thirteen", "Fourteen", "Fifteen", "Sixteen", "Seventeen", "Eighteen", "Nineteen"]
  const tens = ["", "", "Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]
  const two = (x: number) => (x < 20 ? ones[x] : `${tens[Math.floor(x / 10)]}${x % 10 ? ` ${ones[x % 10]}` : ""}`)
  const three = (x: number) => `${x >= 100 ? `${ones[Math.floor(x / 100)]} Hundred${x % 100 ? " " : ""}` : ""}${two(x % 100)}`
  if (!n) return "Zero"
  const parts: string[] = []
  const crore = Math.floor(n / 10000000)
  const lakh = Math.floor((n % 10000000) / 100000)
  const thousand = Math.floor((n % 100000) / 1000)
  const rest = n % 1000
  if (crore) parts.push(`${two(crore)} Crore`)
  if (lakh) parts.push(`${two(lakh)} Lakh`)
  if (thousand) parts.push(`${two(thousand)} Thousand`)
  if (rest) parts.push(three(rest))
  return parts.join(" ")
}

export function BillingPage() {
  useDocumentTitle("Billing")
  const { user } = useAuth()
  const [tab, setTab] = useState<"bill" | "hist">("bill")
  const [billKind, setBillKind] = useState<"tyre" | "service">("tyre")
  const [purchaseHistory, setPurchaseHistory] = useState<PurchaseHistory | null>(null)
  const [historyStatus, setHistoryStatus] = useState<"idle" | "loading" | "ready" | "error">("idle")
  const [historyError, setHistoryError] = useState<string | null>(null)
  const [intelligence, setIntelligence] = useState<CustomerIntelligence | null>(null)
  const [intelligenceStatus, setIntelligenceStatus] = useState<"idle" | "loading" | "ready" | "error">("idle")
  const [intelligenceError, setIntelligenceError] = useState<string | null>(null)
  const [intelligenceRetry, setIntelligenceRetry] = useState(0)
  const [board, setBoard] = useState<BillingBoard | null>(null)
  const [history, setHistory] = useState<BillHistoryItem[]>([])
  const [problem, setProblem] = useState<string | null>(null)
  const [toast, setToast] = useState<string | null>(null)
  const [phone, setPhone] = useState("")
  const [name, setName] = useState("")
  const [segment, setSegment] = useState("Private")
  const [vehicle, setVehicle] = useState("")
  const [model, setModel] = useState("")
  const [odometer, setOdometer] = useState("")
  const [customer, setCustomer] = useState<CustomerLookup | null>(null)
  const [customerQuery, setCustomerQuery] = useState("")
  const [customerMatches, setCustomerMatches] = useState<{ id: number; name: string; mobile: string | null; segment: string }[]>([])
  const [size, setSize] = useState("185/65 R15")
  const [qty, setQty] = useState(4)
  const [currentTyre, setCurrentTyre] = useState("—")
  const [condition, setCondition] = useState("Worn")
  const [usage, setUsage] = useState("City")
  const [wants, setWants] = useState("Long life")
  const [pickId, setPickId] = useState("")
  const [pickQty, setPickQty] = useState("4")
  const [lines, setLines] = useState<DraftLine[]>([])
  const [services, setServices] = useState<DraftService[]>([])
  const [discount, setDiscount] = useState("")
  const [discountReason, setDiscountReason] = useState(DISCOUNT_REASONS[0])
  const [pay, setPay] = useState("UPI")
  const [email, setEmail] = useState("")
  const [gstin, setGstin] = useState("")
  const [brandFilter, setBrandFilter] = useState<Record<string, boolean>>({})
  const [budget, setBudget] = useState("")
  const [inStock, setInStock] = useState(false)
  const [compare, setCompare] = useState<Record<number, boolean>>({})
  const [lostOpen, setLostOpen] = useState(false)
  const [invoice, setInvoice] = useState<Invoice | null>(null)
  const [fresh, setFresh] = useState(false)
  const [busy, setBusy] = useState(false)
  const [billKey, setBillKey] = useState(() => crypto.randomUUID())
  const historyRequest = useRef(0)
  const intelligenceRequest = useRef(0)
  const intelligenceVehicle = useRef("")

  useEffect(() => {
    const controller = new AbortController()
    Promise.all([fetchBilling(), fetchBills()])
      .then(([next, bills]) => {
        if (controller.signal.aborted) return
        setBoard(next)
        setHistory(bills.items)
        if (next.sizes[0] && !next.sizes.includes(size)) {
          setSize(next.sizes[0])
        }
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setProblem(errorMessage(error, "Billing could not be loaded."))
      })
    return () => controller.abort()
  }, [size])

  function completeVehicle(value: string): string | null {
    const trimmed = value.trim()
    if (!trimmed || trimmed.replace(/\s/g, "").length < 6) return null
    return trimmed
  }

  function loadIntelligence(customerId: number, nextSize: string, nextVehicle: string) {
    const requestId = intelligenceRequest.current + 1
    intelligenceRequest.current = requestId
    intelligenceVehicle.current = nextVehicle
    setIntelligence(null)
    setIntelligenceStatus("loading")
    setIntelligenceError(null)
    const params: { size?: string; vehicle_no?: string } = {}
    if (nextSize.trim()) params.size = nextSize.trim()
    const registration = completeVehicle(nextVehicle)
    if (registration) params.vehicle_no = registration
    fetchCustomerIntelligence(customerId, params)
      .then((next) => {
        if (intelligenceRequest.current !== requestId) return
        setIntelligence(next)
        setIntelligenceStatus("ready")
      })
      .catch((error: unknown) => {
        if (intelligenceRequest.current !== requestId) return
        setIntelligence(null)
        setIntelligenceStatus("error")
        setIntelligenceError(errorMessage(error, "Customer intelligence could not be loaded."))
      })
  }

  useEffect(() => {
    if (!customer) {
      intelligenceRequest.current += 1
      intelligenceVehicle.current = ""
      setIntelligence(null)
      setIntelligenceStatus("idle")
      setIntelligenceError(null)
      return
    }
    loadIntelligence(customer.id, size, vehicle)
  }, [customer?.id, size, intelligenceRetry])

  useEffect(() => {
    if (!customer) return
    const handle = window.setTimeout(() => {
      if (vehicle === intelligenceVehicle.current) return
      if (!completeVehicle(vehicle)) return
      loadIntelligence(customer.id, size, vehicle)
    }, 600)
    return () => window.clearTimeout(handle)
  }, [customer?.id, size, vehicle])

  const interstate = Boolean(board?.home_state && /^\d\d/.test(gstin) && gstin.slice(0, 2) !== board.home_state)
  const discountPercent = Math.max(0, Math.min(Number(board?.discount_cap ?? 0), Number(discount) || 0))
  const followUpFree = useMemo(
    () =>
      historyStatus === "ready" && purchaseHistory && board
        ? followUpFreeServices(purchaseHistory.bills, board.free_rule, workshopToday())
        : [],
    [historyStatus, purchaseHistory, board],
  )
  const totals = useMemo(
    () =>
      previewTotal({
        lines,
        services,
        catalogue: board?.services ?? [],
        freeRule: board?.free_rule ?? { min_tyres: 4, services: [] },
        followUpFree,
        discountPercent,
        interstate,
      }),
    [lines, services, board, followUpFree, discountPercent, interstate],
  )

  const sizeProducts = (board?.products ?? []).filter((product) => product.size === size)
  const suggested = sizeProducts
    .filter((product) => {
      const anyBrand = Object.values(brandFilter).some(Boolean)
      if (anyBrand && !brandFilter[product.brand_code]) return false
      if (inStock && product.stock < 1) return false
      if (budget && (product.selling == null || product.selling > Number(budget))) return false
      return true
    })
    .sort((a, b) => b.stock - a.stock || (a.selling ?? Number.POSITIVE_INFINITY) - (b.selling ?? Number.POSITIVE_INFINITY))
    .slice(0, 6)

  function resetPurchaseHistory() {
    historyRequest.current += 1
    setPurchaseHistory(null)
    setHistoryStatus("idle")
    setHistoryError(null)
  }

  function clearBill() {
    setPhone("")
    setName("")
    setSegment("Private")
    setVehicle("")
    setModel("")
    setOdometer("")
    setCustomer(null)
    setLines([])
    setServices([])
    setDiscount("")
    setEmail("")
    setGstin("")
    setLostOpen(false)
    setPay("UPI")
    setBillKey(crypto.randomUUID())
    resetPurchaseHistory()
  }

  async function loadPurchaseHistory(customerId: number) {
    const requestId = historyRequest.current + 1
    historyRequest.current = requestId
    setHistoryStatus("loading")
    setHistoryError(null)
    setPurchaseHistory(null)
    try {
      const first = await fetchPurchaseHistory({ customer_id: customerId, page: 1, page_size: 100 })
      const bills = [...first.bills]
      const seen = new Set(first.bills.map((bill) => bill.id))
      let page = 1
      while (bills.length < first.total) {
        page += 1
        const next = await fetchPurchaseHistory({ customer_id: customerId, page, page_size: 100 })
        if (historyRequest.current !== requestId) return
        if (!next.bills.length) break
        for (const bill of next.bills) {
          if (seen.has(bill.id)) continue
          seen.add(bill.id)
          bills.push(bill)
        }
      }
      if (historyRequest.current !== requestId) return
      setPurchaseHistory({ ...first, page: 1, page_size: bills.length || first.page_size, bills })
      setHistoryStatus("ready")
    } catch (error) {
      if (historyRequest.current !== requestId) return
      setPurchaseHistory(null)
      setHistoryStatus("error")
      setHistoryError(errorMessage(error, "Purchase history could not be loaded."))
    }
  }

  function applyCustomer(found: CustomerLookup) {
    setCustomer(found)
    setPhone(found.mobile ?? "")
    setName(found.name)
    setSegment(found.segment)
    setGstin(found.gstin)
    setEmail(found.email)
    const first = found.vehicles[0]
    if (first) {
      setVehicle(first.vehicle_no)
      setModel(first.model)
      if (first.size) setSize(first.size)
      if (first.odometer) setOdometer(String(first.odometer))
    }
    if (found.wants) setWants(found.wants)
    if (found.usage) setUsage(found.usage)
    void loadPurchaseHistory(found.id)
  }

  async function onPhone(value: string) {
    setPhone(value)
    const digits = value.replace(/\D/g, "")
    if (digits.length !== 10) {
      setCustomer(null)
      resetPurchaseHistory()
      return
    }
    try {
      const found = await lookupCustomer(digits)
      applyCustomer(found)
      setToast(`Returning customer: ${found.name}`)
    } catch {
      setCustomer(null)
      resetPurchaseHistory()
    }
  }

  async function onVehicle(value: string) {
    setVehicle(value)
    if (value.replace(/\s/g, "").length < 6) return
    try {
      const found = await lookupVehicle(value)
      applyCustomer(found)
      setVehicle(found.vehicle_no ?? value)
      setModel(found.model ?? "")
      if (found.size) setSize(found.size)
      setToast(`Vehicle found: ${found.model || found.vehicle_no} · ${found.name}`)
    } catch {
      /* vehicle is new */
    }
  }

  function addProduct(productId: number, quantity: number) {
    const product = board?.products.find((row) => row.id === productId)
    if (!product) return
    if (product.selling == null || product.selling <= 0) {
      setToast("Set a selling price in Price lists before billing this tyre.")
      return
    }
    if (product.stock < quantity) {
      setToast("Not enough stock for this bill.")
      return
    }
    setLines((current) => {
      const existing = current.find((line) => line.product.id === product.id)
      if (existing) {
        return current.map((line) => (line.product.id === product.id ? { ...line, quantity } : line))
      }
      return [...current, { product, quantity, price: product.selling ?? 0 }]
    })
  }

  async function generate() {
    if (!board) return
    setBusy(true)
    setProblem(null)
    try {
      if (lines.some((line) => line.product.selling == null || line.product.selling <= 0)) {
        setProblem("Set a selling price in Price lists before billing this tyre.")
        return
      }
      if (customer && !name.trim()) {
        setProblem("Enter the customer name.")
        return
      }
      if (customer && historyStatus !== "ready") {
        setProblem("Purchase history is still loading.")
        return
      }
      const saved = await saveBill({
        idempotency_key: billKey,
        customer_id: customer?.id ?? null,
        phone,
        name,
        segment,
        vehicle_no: vehicle,
        model,
        odometer: odometer ? Number(odometer) : null,
        payment_mode: pay,
        paid_amount: totals.total,
        email,
        customer_gstin: gstin,
        discount_percent: discountPercent,
        discount_reason: discountPercent ? discountReason : null,
        requirement_size: size,
        requirement_qty: qty,
        current_tyre: currentTyre,
        condition,
        usage,
        wants,
        lines: lines.map((line) => ({ product_id: line.product.id, quantity: line.quantity, price: line.price })),
        services: services.map((item) => ({ name: item.name, charge: item.charge })),
      })
      setInvoice(saved)
      setFresh(true)
      const bills = await fetchBills()
      setHistory(bills.items)
      const next = await fetchBilling()
      setBoard(next)
      clearBill()
    } catch (error) {
      setProblem(errorMessage(error, "The bill could not be saved."))
    } finally {
      setBusy(false)
    }
  }

  async function lost(reason: string) {
    setBusy(true)
    try {
      const saved = await saveLostSale({ customer_id: customer?.id ?? null, phone, name, size, quantity: qty, reason, vehicle_no: vehicle })
      setToast(saved.message)
      clearBill()
    } catch (error) {
      setProblem(errorMessage(error, "The lost sale could not be saved."))
    } finally {
      setBusy(false)
    }
  }

  function download(doc: Invoice) {
    const rows = [
      ...doc.lines.map((line) => `<tr><td>${line.description}</td><td>${line.hsn}</td><td>${line.quantity}</td><td>${line.price}</td><td>${line.amount}</td></tr>`),
      ...doc.services.map((line) => `<tr><td>${serviceLabel(line.name)}${line.free ? " (free)" : ""}</td><td>${line.hsn}</td><td>${line.quantity}</td><td>${line.free ? 0 : line.rate}</td><td>${line.amount}</td></tr>`),
    ].join("")
    const foot = doc.footer_note ? `<br>${doc.footer_note}` : ""
    const warranty = doc.service_only ? "Service as per job done on the vehicle above." : "Tyre warranty as per manufacturer. Keep this bill for warranty claims."
    const html = `<!doctype html><html><head><meta charset="utf-8"><title>${doc.number}</title></head><body><h1>TAX INVOICE</h1><p>${doc.dealer.trade_name}<br>GSTIN ${doc.dealer.gstin}</p><p>Invoice no ${doc.number}<br>Date ${doc.date}</p><p>${doc.customer}<br>${doc.phone || "Number unavailable"}<br>${doc.vehicle}</p><table border="1" cellpadding="6">${rows}</table><p>Taxable ${doc.taxable}</p><p>GST ${doc.gst}</p><p><b>Total ${doc.total}</b></p><p>Rupees ${words(doc.total)} only · Paid by ${doc.payment_mode}</p><p>${warranty}${foot}<br>Billed on Black'N'Round</p><script>window.onload=function(){window.print()}</script></body></html>`
    const blob = new Blob([html], { type: "text/html" })
    const url = URL.createObjectURL(blob)
    const link = document.createElement("a")
    link.href = url
    link.download = `${doc.number.replaceAll("/", "-")}.html`
    link.click()
    URL.revokeObjectURL(url)
  }

  if (problem && !board) {
    return <p className="note">{problem}</p>
  }
  if (!board) {
    return <p className="note">Loading billing…</p>
  }

  return (
    <div>
      <div className="subtabs">
        <button type="button" className={tab === "bill" ? "on" : ""} onClick={() => setTab("bill")}>
          New bill
        </button>
        <button type="button" className={tab === "hist" ? "on" : ""} onClick={() => setTab("hist")}>
          Bill history
        </button>
      </div>
      {toast ? <p className="note">{toast}</p> : null}
      {problem ? <p className="note">{problem}</p> : null}
      {tab === "bill" ? (
        <div className="bill-head">
          <div className="seg" role="group" aria-label="Bill type">
            <button type="button" className={billKind === "tyre" ? "on" : ""} onClick={() => setBillKind("tyre")}>
              Tyre bill
            </button>
            <button type="button" className={billKind === "service" ? "on" : ""} onClick={() => setBillKind("service")}>
              Service bill
            </button>
          </div>
          <span className="note">Tyre and service items can still share one bill. Totals stay on the existing billing rules.</span>
        </div>
      ) : null}
      {tab === "hist" ? (
        <section className="card">
          <h3>
            Recent bills <small>tyre and service bills, newest first, plus any saved today</small>
          </h3>
            <div className="tw">
              <table>
                <thead>
                  <tr>
                    <th>Bill no</th>
                    <th>Date</th>
                    <th>Customer</th>
                    <th>Vehicle</th>
                    <th className="n">Tyres</th>
                    <th className="n">Amount</th>
                    <th>Payment</th>
                    <th>Tally</th>
                    <th></th>
                  </tr>
                </thead>
                <tbody>
                  {history.length === 0 ? (
                    <tr>
                      <td colSpan={9}>No bills recorded yet.</td>
                    </tr>
                  ) : null}
                  {history.map((row) => (
                    <tr key={row.id}>
                      <td>
                        {row.number} {row.service_only ? <span className="pill">Service</span> : null}
                      </td>
                      <td>{shortDate(row.date)}</td>
                      <td>{row.customer}</td>
                      <td>{row.vehicle}</td>
                      <td className="n">{row.tyres ?? "—"}</td>
                      <td className="n">{rupees(row.amount)}</td>
                      <td>{row.payment}</td>
                      <td>{row.tally}</td>
                      <td>
                        <button
                          type="button"
                          className="btn sm"
                          onClick={() => {
                            void fetchBill(row.id).then((doc) => {
                              setInvoice(doc)
                              setFresh(false)
                            })
                          }}
                        >
                          View bill
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
        </section>
      ) : (
        <div className="bill-grid">
          <div>
          <section className="card">
            <h3>
              <span className="step"><b>1</b></span> Customer & vehicle
            </h3>
            <div className="form">
              <div className="f">
                <label htmlFor="b-phone">Phone</label>
                <input id="b-phone" inputMode="tel" placeholder="10-digit mobile" value={phone} onChange={(event) => void onPhone(event.target.value)} />
              </div>
              <div className="f">
                <label htmlFor="b-find">Find customer</label>
                <input
                  id="b-find"
                  placeholder="Name or customer ID"
                  value={customerQuery}
                  onChange={(event) => {
                    const value = event.target.value
                    setCustomerQuery(value)
                    if (value.trim().length < 2) {
                      setCustomerMatches([])
                      return
                    }
                    void searchCustomers(value.trim())
                      .then((found) => {
                        const unique = found.items.filter((row, index, all) => all.findIndex((item) => item.id === row.id) === index)
                        setCustomerMatches(unique)
                      })
                      .catch(() => setCustomerMatches([]))
                  }}
                />
                {customerMatches.length ? (
                  <div className="note">
                    {customerMatches.map((row) => (
                      <button
                        key={row.id}
                        type="button"
                        className="lnk"
                        onClick={() => {
                          void fetchCustomerRecord(row.id).then((found) => {
                            applyCustomer(found)
                            setCustomerMatches([])
                            setCustomerQuery(found.name)
                          })
                        }}
                      >
                        {row.name}{row.mobile ? ` · ${row.mobile}` : " · no mobile"} · {row.segment}
                      </button>
                    ))}
                  </div>
                ) : null}
              </div>
              <div className="f">
                <label htmlFor="b-name">Name</label>
                <input id="b-name" value={name} onChange={(event) => setName(event.target.value)} />
              </div>
              <div className="f">
                <label htmlFor="b-seg">Segment</label>
                <select id="b-seg" value={segment} onChange={(event) => setSegment(event.target.value)}>
                  {SEGMENTS.map((item) => (
                    <option key={item}>{item}</option>
                  ))}
                </select>
              </div>
              <div className="f">
                <label htmlFor="b-reg">Vehicle no.</label>
                <input id="b-reg" placeholder="KL 07 AB 1234" value={vehicle} onChange={(event) => void onVehicle(event.target.value)} />
              </div>
              <div className="f">
                <label htmlFor="b-model">Model</label>
                <input id="b-model" value={model} onChange={(event) => setModel(event.target.value)} />
              </div>
              <div className="f">
                <label htmlFor="b-odo">Odometer (km)</label>
                <input id="b-odo" inputMode="numeric" placeholder="e.g. 42000" value={odometer} onChange={(event) => setOdometer(event.target.value)} />
              </div>
            </div>
            {customer ? (
              <div className="bcust">
                <b>Returning customer</b>
                <div className="meta">{customer.name}{customer.mobile ? ` · ${customer.mobile}` : " · Number unavailable"} · details filled from the saved customer record</div>
              </div>
            ) : null}
            {customer && customer.vehicles.length > 1 ? (
              <div className="crow">
                <span className="cl">Vehicles</span>
                <div className="chips">
                  {customer.vehicles.map((item) => (
                    <button
                      key={item.vehicle_no}
                      type="button"
                      className={`chip${vehicle === item.vehicle_no ? " on" : ""}`}
                      onClick={() => {
                        setVehicle(item.vehicle_no)
                        setModel(item.model)
                        if (item.size) setSize(item.size)
                        setOdometer(item.odometer ? String(item.odometer) : "")
                      }}
                    >
                      {item.vehicle_no}
                    </button>
                  ))}
                </div>
              </div>
            ) : null}
            {customer ? (
              <div className="hist" style={{ marginTop: 10 }}>
                <div className="lbl">Customer history{customer.needs_review ? " · needs review" : ""}</div>
                {customer.last_bill ? (
                  <div>
                    <b>{shortDate(customer.last_bill.date)}</b> ·{" "}
                    {customer.last_bill.lines.map((line) => `${line.quantity} × ${line.brand_name} ${line.size}`).join(", ")} · {rupees(customer.last_bill.tyre_amount)}
                  </div>
                ) : null}
                <div>
                  {customer.service_visits} service visits · {customer.free_services} free services ({rupees(customer.free_service_value)})
                  {customer.complaints ? ` · ${customer.complaints} complaint${customer.complaints > 1 ? "s" : ""}: ${customer.complaint_reason}` : " · no complaints"}
                </div>
                {customer.wants ? (
                  <div>
                    Last time asked for: <b>{customer.wants}</b>, drives mostly <b>{customer.usage}</b>
                  </div>
                ) : null}
              </div>
            ) : phone.replace(/\D/g, "").length >= 10 ? (
              <div className="bnew">New customer. Details save with the bill.</div>
            ) : null}
          </section>
          <section className="card">
            <h3>
              <span className="step"><b>2</b></span> {billKind === "service" ? "Services" : "Tyres and services"}
            </h3>
            <div className="step">
              <b>2</b>Requirement
            </div>
            <div className="form">
              <div className="f">
                <label htmlFor="b-size">Tyre size</label>
                <select id="b-size" value={size} onChange={(event) => setSize(event.target.value)}>
                  {(board.sizes.length ? board.sizes : [size]).map((item) => (
                    <option key={item}>{item}</option>
                  ))}
                </select>
              </div>
              <div className="f">
                <label htmlFor="b-qty">Quantity</label>
                <select id="b-qty" value={qty} onChange={(event) => setQty(Number(event.target.value))}>
                  {[1, 2, 4, 5].map((item) => (
                    <option key={item}>{item}</option>
                  ))}
                </select>
              </div>
              <div className="f">
                <label htmlFor="b-cur">Current tyre</label>
                <select id="b-cur" value={currentTyre} onChange={(event) => setCurrentTyre(event.target.value)}>
                  {["—", ...board.brands.map((brand) => brand.name), "Other"].map((item) => (
                    <option key={item}>{item}</option>
                  ))}
                </select>
              </div>
              <div className="f">
                <label htmlFor="b-cond">Condition</label>
                <select id="b-cond" value={condition} onChange={(event) => setCondition(event.target.value)}>
                  {CONDITIONS.map((item) => (
                    <option key={item}>{item}</option>
                  ))}
                </select>
              </div>
            </div>
            <div className="crow">
              <span className="cl">Usage</span>
              <div className="chips">
                {USES.map((item) => (
                  <button key={item} type="button" className={`chip${usage === item ? " on" : ""}`} onClick={() => setUsage(item)}>
                    {item}
                  </button>
                ))}
              </div>
            </div>
            <div className="crow">
              <span className="cl">Wants</span>
              <div className="chips">
                {WANTS.map((item) => (
                  <button key={item} type="button" className={`chip${wants === item ? " on" : ""}`} onClick={() => setWants(item)}>
                    {item}
                  </button>
                ))}
              </div>
            </div>

            <div className="step">
              <b>3</b>Bill <span className="note">tyres and service on one bill</span>
            </div>
            {billKind === "service" && lines.length === 0 ? (
              <p className="note">Service bill. Add services below. Switch to Tyre bill to add tyres.</p>
            ) : null}
            {billKind === "tyre" || lines.length > 0 ? (
            <>
            <div className="form">
              <div className="f">
                <label htmlFor="pk-sku">Add tyre · {size}</label>
                <select id="pk-sku" value={pickId} onChange={(event) => setPickId(event.target.value)}>
                  <option value="">Choose a tyre</option>
                  {sizeProducts
                    .slice()
                    .sort((a, b) => b.stock - a.stock)
                    .map((product) => (
                      <option key={product.id} value={product.id} disabled={product.stock < 1}>
                        {product.brand_name} {product.pattern} · {product.selling == null ? "No selling price" : rupees(product.selling)} · {product.stock ? `${product.stock} in stock` : "out of stock"}
                      </option>
                    ))}
                </select>
              </div>
              <div className="f">
                <label htmlFor="pk-qty">Qty</label>
                <input id="pk-qty" inputMode="numeric" value={pickQty} onChange={(event) => setPickQty(event.target.value)} />
              </div>
              <button type="button" className="btn pri" onClick={() => addProduct(Number(pickId), Number(pickQty) || qty)}>
                Add to bill
              </button>
            </div>
            {lines.length ? (
              <div className="tw">
                <table>
                  <thead>
                    <tr>
                      <th>Tyre</th>
                      <th className="n">Qty</th>
                      <th className="n">List price</th>
                      <th className="n">Price charged</th>
                      <th className="n">Discount</th>
                      <th className="n">Amount</th>
                      <th></th>
                    </tr>
                  </thead>
                  <tbody>
                    {lines.map((line, index) => {
                      const cut = (line.product.selling ?? 0) - line.price
                      return (
                        <tr key={line.product.id}>
                          <td>
                            {line.product.brand_name} {line.product.size}
                            <div className="note">{line.product.pattern}</div>
                          </td>
                          <td className="n">
                            <input
                              className="cell n"
                              style={{ width: 46 }}
                              value={line.quantity}
                              onChange={(event) =>
                                setLines((current) => current.map((row, rowIndex) => (rowIndex === index ? { ...row, quantity: Number(event.target.value) || 1 } : row)))
                              }
                            />
                          </td>
                          <td className="n">
                            {rupees(line.product.selling)}
                            <div className="note">RSP {rupees(line.product.rsp)}</div>
                          </td>
                          <td className="n">
                            <input
                              className="cell n strong"
                              aria-label="Price charged per tyre"
                              value={line.price}
                              onChange={(event) =>
                                setLines((current) => current.map((row, rowIndex) => (rowIndex === index ? { ...row, price: Number(event.target.value) || 0 } : row)))
                              }
                            />
                          </td>
                          <td className="n">{cut > 0 && line.product.selling ? `${rupees(-cut)} · ${((cut / line.product.selling) * 100).toFixed(1)}%` : "—"}</td>
                          <td className="n">
                            <b>{rupees(line.quantity * line.price)}</b>
                          </td>
                          <td>
                            <button type="button" aria-label="Remove" onClick={() => setLines((current) => current.filter((_, rowIndex) => rowIndex !== index))}>
                              ✕
                            </button>
                          </td>
                        </tr>
                      )
                    })}
                  </tbody>
                </table>
              </div>
            ) : billKind === "tyre" ? (
              <p className="note">No tyres on this bill. For a service-only visit, just pick the services below.</p>
            ) : null}
            </>
            ) : null}
            <div className="crow" style={{ marginTop: 12 }}>
              <span className="cl">Services</span>
              <div className="chips">
                {BILL_SERVICES.map((item) => {
                  const picked = services.find((row) => row.name === item)
                  const row = totals.serviceRows.find((service) => service.name === item)
                  if (!picked || !row) {
                    return (
                      <button key={item} type="button" className="chip" onClick={() => setServices((current) => [...current, { name: item, charge: null }])}>
                        + {serviceLabel(item)}
                      </button>
                    )
                  }
                  return (
                    <span key={item} className="chip on">
                      <button type="button" onClick={() => setServices((current) => current.filter((service) => service.name !== item))}>
                        {serviceLabel(item)} ×
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          setServices((current) => current.map((service) => (service.name === item ? { ...service, charge: row.free } : service)))
                        }
                      >
                        {row.free ? "Free" : rupees(row.value)}
                      </button>
                    </span>
                  )
                })}
              </div>
            </div>
            <p className="note">Tap a service to add it. Tap its price to make it free, tap “Free” to charge it.</p>
            <div className="form">
              <div className="f">
                <label htmlFor="b-disc">Discount %</label>
                <input id="b-disc" inputMode="decimal" placeholder={`max ${board.discount_cap}%`} value={discount} onChange={(event) => setDiscount(event.target.value)} />
              </div>
              <div className="f">
                <label htmlFor="b-dwhy">Reason</label>
                <select id="b-dwhy" value={discountReason} onChange={(event) => setDiscountReason(event.target.value)}>
                  {DISCOUNT_REASONS.map((item) => (
                    <option key={item}>{item}</option>
                  ))}
                </select>
              </div>
            </div>
            <div className="tot">
              {totals.tyreQty ? (
                <>
                  {totals.list - totals.tyres > 0.5 ? (
                    <>
                      <div>
                        <span>Tyres at list price ({totals.tyreQty})</span>
                        <span>{rupees(totals.list)}</span>
                      </div>
                      <div>
                        <span>Price cut on tyres</span>
                        <span>{rupees(totals.tyres - totals.list)}</span>
                      </div>
                    </>
                  ) : null}
                  <div>
                    <span>Tyres ({totals.tyreQty})</span>
                    <span>{rupees(totals.tyres)}</span>
                  </div>
                </>
              ) : null}
              {totals.serviceRows.map((row) => (
                <div key={row.name}>
                  <span>
                    {serviceLabel(row.name)}
                    {row.free ? ` FREE (value ${rupees(row.value)})` : ""}
                  </span>
                  <span>{row.free ? "₹0" : rupees(row.value)}</span>
                </div>
              ))}
              {totals.discount ? (
                <div>
                  <span>
                    Discount {discountPercent}% · {discountReason}
                  </span>
                  <span>{rupees(-totals.discount)}</span>
                </div>
              ) : null}
              {totals.tax.map((row) => (
                <div key={row.rate}>
                  <span>{interstate ? `IGST ${row.rate}%` : `GST ${row.rate}% (CGST ${row.rate / 2}% + SGST ${row.rate / 2}%)`}</span>
                  <span>{rupees(row.gst)}</span>
                </div>
              ))}
              <div className="g">
                <span>Total</span>
                <span>{rupees(totals.total)}</span>
              </div>
            </div>
            {totals.freeValue ? <p className="note">{rupees(totals.freeValue)} of free service given on this bill.</p> : null}
            <div className="step">
              <b>4</b>Payment <span className="note">Cash, UPI, card, bank transfer or cheque</span>
            </div>
            <div className="form">
              <div className="f">
                <label>Paid by</label>
                <div className="chips">
                  {PAYMENT_METHODS.map((item) => (
                    <button key={item} type="button" className={`chip${pay === item ? " on" : ""}`} onClick={() => setPay(item)}>
                      {item}
                    </button>
                  ))}
                </div>
              </div>
              <div className="f">
                <label htmlFor="b-email">Email bill to</label>
                <input id="b-email" type="email" placeholder="customer@email.com" value={email} onChange={(event) => setEmail(event.target.value)} />
              </div>
              <div className="f">
                <label htmlFor="b-gstin">Customer GSTIN{interstate ? " · other state: IGST" : ""}</label>
                <input id="b-gstin" maxLength={15} placeholder="for business buyers" value={gstin} onChange={(event) => setGstin(event.target.value.toUpperCase())} />
              </div>
            </div>
            <div className="row" style={{ marginTop: 12 }}>
              <div>
                <div className="lbl">Bill total · paid by {pay}</div>
                <div className="amt">{rupees(totals.total)}</div>
              </div>
              <span className="sp" />
              <button type="button" className="btn ghost" onClick={clearBill}>
                Clear
              </button>
              <button type="button" className="btn" onClick={() => setLostOpen((open) => !open)}>
                Customer didn’t buy
              </button>
              <button type="button" className="btn pri" disabled={busy} onClick={() => void generate()}>
                {email ? "Generate and email bill" : "Generate bill"}
              </button>
            </div>
            {lostOpen ? (
              <div style={{ marginTop: 10 }}>
                <div className="lbl">Why didn’t they buy? Tap one to save</div>
                <div className="chips">
                  {LOST_REASONS.map((reason) => (
                    <button key={reason} type="button" className="chip" disabled={busy} onClick={() => void lost(reason)}>
                      {reason}
                    </button>
                  ))}
                </div>
                <p className="note">Saved in three places: CRM → Enquiries ({phone ? "to call back" : "number unavailable, so a call-back number is not stored"}), Analytics → Sales (lost sales by reason) and, if the size was out of stock, Analytics → Stock and the Back-in-stock call list.</p>
              </div>
            ) : null}
          </section>
          </div>
          <div>
          <PurchaseHistoryPanel history={purchaseHistory} status={historyStatus} error={historyError} />
          <RecommendationsPanel
            history={purchaseHistory}
            status={historyStatus}
            intelligence={intelligence}
            intelligenceStatus={intelligenceStatus}
            intelligenceError={intelligenceError}
            onRetryIntelligence={() => setIntelligenceRetry((value) => value + 1)}
          />
          {billKind === "tyre" ? (
          <section className="card">
            <h3>
              Suggested tyres <small>{size} · {usage} · {wants}</small>
            </h3>
            <div className="chips" style={{ marginBottom: 10 }}>
              {board.brands.map((brand) => (
                <button
                  key={brand.code}
                  type="button"
                  className={`chip${brandFilter[brand.code] ? " on" : ""}`}
                  onClick={() => setBrandFilter((current) => ({ ...current, [brand.code]: !current[brand.code] }))}
                >
                  {brand.name}
                </button>
              ))}
            </div>
            <div className="form">
              <div className="f">
                <label htmlFor="b-budget">MOP ₹/tyre</label>
                <input id="b-budget" inputMode="numeric" placeholder="Usual MOP" value={budget} onChange={(event) => setBudget(event.target.value)} />
              </div>
              <label className="note">
                <input type="checkbox" checked={inStock} onChange={(event) => setInStock(event.target.checked)} /> In stock only
              </label>
            </div>
            {suggested.length === 0 ? (
              <p className="note">No tyre matches these filters. Clear a filter, or record this as a lost sale so purchase knows the demand.</p>
            ) : (
              suggested.map((product, index) => (
                <div key={product.id} className="card" style={{ marginTop: 8 }}>
                  <div>
                    <b>
                      {index + 1}. {product.brand_name} {product.pattern}
                    </b>
                    <div className="note">
                      {product.stock} in stock · RSP {rupees(product.rsp)}
                    </div>
                    {user?.capabilities.see_margin && product.invoice != null ? (
                      <div className="note">Invoice {rupees(product.invoice)}</div>
                    ) : null}
                  </div>
                  <div className="row">
                    <label className="note">
                      <input
                        type="checkbox"
                        checked={Boolean(compare[product.id])}
                        onChange={(event) => setCompare((current) => ({ ...current, [product.id]: event.target.checked }))}
                      />{" "}
                      Compare
                    </label>
                    <button type="button" className="btn sm pri" onClick={() => addProduct(product.id, qty)}>
                      {lines.some((line) => line.product.id === product.id) ? "Added" : "Add"}
                    </button>
                  </div>
                </div>
              ))
            )}
            {Object.values(compare).filter(Boolean).length >= 2 ? (
              <div className="tw" style={{ marginTop: 12 }}>
                <table>
                  <thead>
                    <tr>
                      <th></th>
                      {suggested
                        .filter((product) => compare[product.id])
                        .slice(0, 3)
                        .map((product) => (
                          <th key={product.id}>
                            {product.brand_name}
                            <div className="note">{product.pattern}</div>
                          </th>
                        ))}
                    </tr>
                  </thead>
                  <tbody>
                    {(
                      [
                        ["Selling price", (product: (typeof suggested)[number]) => rupees(product.selling)],
                        ["RSP", (product: (typeof suggested)[number]) => rupees(product.rsp)],
                        ["Warranty", (product: (typeof suggested)[number]) => `${product.warranty_years ?? 0} yrs`],
                        ["Load / speed", (product: (typeof suggested)[number]) => `${product.load_index ?? ""} ${product.speed_rating ?? ""}`],
                        ["In stock", (product: (typeof suggested)[number]) => String(product.stock)],
                      ] as const
                    ).map(([label, render]) => (
                      <tr key={label}>
                        <td>{label}</td>
                        {suggested
                          .filter((product) => compare[product.id])
                          .slice(0, 3)
                          .map((product) => (
                            <td key={product.id}>{render(product)}</td>
                          ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            ) : null}
          </section>
          ) : null}
          </div>
        </div>
      )}
      {invoice ? (
        <div className="card" role="dialog" aria-label="TAX INVOICE" style={{ marginTop: 16 }}>
          <div className="row">
            <div>
              <div className="lbl">{fresh ? (invoice.service_only ? "Service bill saved · queued for Tally" : "Bill saved · stock updated · queued for Tally") : "Bill"}</div>
              <h2>{invoice.number}</h2>
            </div>
            <span className="sp" />
            <button
              type="button"
              className="btn"
              onClick={() => {
                setInvoice(null)
                setFresh(false)
              }}
            >
              {fresh ? "New bill" : "Close"}
            </button>
          </div>
          <p>
            <b style={{ color: "#f26a1b" }}>TAX INVOICE</b>
          </p>
          <p>
            {invoice.dealer.trade_name || "Workshop"}
            <br />
            {invoice.dealer.address}
            <br />
            GSTIN {invoice.dealer.gstin || "—"}
          </p>
          <p>
            Invoice no <b>{invoice.number}</b>
            <br />
            Date {shortDate(invoice.date)}
          </p>
          <p>
            Billed to <b>{invoice.customer}</b>
            <br />
            {invoice.phone || "Number unavailable"}
            {invoice.customer_gstin ? (
              <>
                <br />
                GSTIN {invoice.customer_gstin}
              </>
            ) : null}
          </p>
          <p>
            Vehicle <b>{invoice.vehicle || "—"}</b> {invoice.model}
          </p>
          <table>
            <thead>
              <tr>
                <th>Description</th>
                <th>HSN/SAC</th>
                <th>Qty</th>
                <th>Rate</th>
                <th>Amount</th>
              </tr>
            </thead>
            <tbody>
              {invoice.lines.map((line) => (
                <tr key={line.description}>
                  <td>{line.description}</td>
                  <td>{line.hsn}</td>
                  <td>{line.quantity}</td>
                  <td>{rupees(line.price)}</td>
                  <td>{rupees(line.amount)}</td>
                </tr>
              ))}
              {invoice.services.map((line) => (
                <tr key={line.name}>
                  <td>
                    {serviceLabel(line.name)}
                    {line.free ? " (free)" : ""}
                  </td>
                  <td>{line.hsn}</td>
                  <td>{line.quantity}</td>
                  <td>{rupees(line.free ? 0 : line.rate)}</td>
                  <td>{rupees(line.amount)}</td>
                </tr>
              ))}
            </tbody>
          </table>
          <p>Taxable value {rupees(invoice.taxable)}</p>
          {invoice.tax.map((row) => (
            <p key={row.rate}>
              {invoice.interstate ? `IGST ${row.rate}% ${rupees(row.igst)}` : `CGST ${row.rate / 2}% ${rupees(row.cgst)} · SGST ${row.rate / 2}% ${rupees(row.sgst)}`}
            </p>
          ))}
          <p>
            <b>Total {rupees(invoice.total)}</b>
          </p>
          <p>
            Rupees {words(invoice.total)} only · Paid by {invoice.payment_mode}
          </p>
          <p className="note">
            {invoice.service_only ? "Service as per job done on the vehicle above." : "Tyre warranty as per manufacturer. Keep this bill for warranty claims."}
            {invoice.footer_note ? (
              <>
                <br />
                {invoice.footer_note}
              </>
            ) : null}
            <br />
            Billed on Black&apos;N&apos;Round
          </p>
          <div className="row">
            <button type="button" className="btn ghost" onClick={() => download(invoice)}>
              Download a copy
            </button>
            <button type="button" className="btn" onClick={() => window.print()}>
              Print
            </button>
          </div>
          <p className="note">Email is stored on the bill. Sending is not available yet, so the bill was not emailed.</p>
        </div>
      ) : null}
    </div>
  )
}
