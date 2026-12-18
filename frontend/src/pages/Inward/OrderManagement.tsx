import { useEffect, useMemo, useRef, useState } from "react"
import {
  billSalesOrder,
  changePurchaseStatus,
  changeSalesStatus,
  createPurchaseOrder,
  createSalesOrder,
  emailSalesOrder,
  fetchOrders,
  searchOrderCustomers,
  payPurchaseOrder,
  paySalesOrder,
  receivePurchaseOrder,
  type OrderBoard,
  type OrderLine,
  type PurchaseOrder,
  type SalesOrder,
} from "../../services/orders"
import { PAYMENT_METHODS } from "../../paymentMethods"
import { errorMessage } from "../../utils/errors"
import { rupees } from "../Products/productsView"

const PO_NEXT: Record<string, string[]> = {
  Draft: ["Placed", "Cancelled"],
  Placed: ["Confirmed by Supplier", "Delayed", "Cancelled"],
  "Confirmed by Supplier": ["Delayed", "Cancelled"],
  Delayed: ["Confirmed by Supplier", "Cancelled"],
  "Partially Received": ["Delayed"],
}
const SO_NEXT: Record<string, string[]> = {
  "Order Placed": ["Payment Pending", "Confirmed", "Cancelled"],
  "Payment Pending": ["Cancelled"],
  "Partially Paid": ["Confirmed", "Cancelled"],
  Confirmed: ["Processing", "Cancelled"],
  Processing: ["Ready for Delivery", "Cancelled"],
  "Ready for Delivery": ["Dispatched", "Cancelled"],
  Dispatched: ["Delivered"],
}
const EMAIL_RE = /^[^@\s]+@[^@\s]+\.[^@\s]+$/

function newKey(): string {
  return `${Date.now()}-${Math.random().toString(16).slice(2)}`
}

function emailLabel(status: string): string {
  if (status === "sent") return "Sent"
  if (status === "failed") return "Failed"
  if (status === "unconfigured") return "Not configured"
  if (status === "pending") return "Sending"
  return "Not sent"
}

function emailNotice(status: string, error: string): string {
  if (status === "sent") return "Confirmation sent."
  if (status === "pending") return "The confirmation is still sending."
  return error || "Email sending is not configured."
}

export function OrderManagement({
  onReceive,
  onNotice,
}: {
  onReceive: (order: PurchaseOrder, lines: OrderLine[]) => void
  onNotice: (message: string) => void
}) {
  const [board, setBoard] = useState<OrderBoard | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const [query, setQuery] = useState("")
  const [status, setStatus] = useState("all")
  const [busy, setBusy] = useState(false)

  async function reload() {
    const next = await fetchOrders()
    setBoard(next)
    setProblem(null)
  }

  useEffect(() => {
    fetchOrders()
      .then(setBoard)
      .catch((error: unknown) => setProblem(errorMessage(error, "Orders could not be loaded.")))
  }, [])

  const purchases = useMemo(() => {
    const needle = query.trim().toLowerCase()
    return (board?.purchase_orders ?? []).filter((order) => {
      if (status !== "all" && order.status !== status) return false
      if (!needle) return true
      return `${order.number} ${order.supplier_name}`.toLowerCase().includes(needle)
    })
  }, [board, query, status])

  const sales = useMemo(() => {
    const needle = query.trim().toLowerCase()
    return (board?.sales_orders ?? []).filter((order) => {
      if (status !== "all" && order.status !== status) return false
      if (!needle) return true
      return `${order.number} ${order.customer_name} ${order.phone ?? ""} ${order.email}`.toLowerCase().includes(needle)
    })
  }, [board, query, status])

  if (problem) return <div className="card"><p>{problem}</p></div>
  if (!board) return <div className="card"><p>Loading orders…</p></div>

  return (
    <>
      <div className="row" style={{ marginBottom: 12, gap: 8 }}>
        <input aria-label="Search orders" placeholder="Search order, supplier, or customer" value={query} onChange={(event) => setQuery(event.target.value)} />
        <select aria-label="Order status" value={status} onChange={(event) => setStatus(event.target.value)}>
          <option value="all">All statuses</option>
          {[...new Set([...board.purchase_orders, ...board.sales_orders].map((order) => order.status))].map((item) => (
            <option key={item} value={item}>{item}</option>
          ))}
        </select>
      </div>
      <PurchaseSection
        board={board}
        orders={purchases}
        busy={busy}
        setBusy={setBusy}
        onReload={reload}
        onNotice={onNotice}
        onReceive={async (order) => {
          try {
            const prefill = await receivePurchaseOrder(order.id)
            onReceive(prefill.order, prefill.lines)
          } catch (error: unknown) {
            onNotice(errorMessage(error, "That purchase order cannot be received."))
          }
        }}
      />
      <SalesSection
        board={board}
        orders={sales}
        busy={busy}
        setBusy={setBusy}
        onReload={reload}
        onNotice={onNotice}
      />
    </>
  )
}

function PurchaseSection({
  board,
  orders,
  busy,
  setBusy,
  onReload,
  onNotice,
  onReceive,
}: {
  board: OrderBoard
  orders: PurchaseOrder[]
  busy: boolean
  setBusy: (value: boolean) => void
  onReload: () => Promise<void>
  onNotice: (message: string) => void
  onReceive: (order: PurchaseOrder) => void
}) {
  const [supplierId, setSupplierId] = useState(board.suppliers[0] ? String(board.suppliers[0].id) : "")
  const [productId, setProductId] = useState(board.products[0] ? String(board.products[0].id) : "")
  const [quantity, setQuantity] = useState("1")
  const [cost, setCost] = useState(board.products[0] ? String(board.products[0].invoice) : "")
  const [expected, setExpected] = useState("")
  const [notes, setNotes] = useState("")
  const supplier = board.suppliers.find((row) => String(row.id) === supplierId)
  const saveKey = useRef(newKey())
  const payKeys = useRef<Record<number, string>>({})
  const [payModes, setPayModes] = useState<Record<number, string>>({})

  async function add(status: "Draft" | "Placed") {
    if (busy) return
    setBusy(true)
    try {
      const saved = await createPurchaseOrder({
        idempotency_key: saveKey.current,
        supplier_id: Number(supplierId),
        expected_at: expected ? new Date(expected).toISOString() : null,
        notes,
        status,
        lines: [{ product_id: Number(productId), quantity: Number(quantity), unit_cost: Number(cost) }],
      })
      saveKey.current = newKey()
      onNotice(`${saved.order.number} saved. Stock stays unchanged until inward is posted.`)
      await onReload()
    } catch (error: unknown) {
      onNotice(errorMessage(error, "The purchase order could not be saved."))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="card" style={{ marginBottom: 16 }}>
      <h3>Purchase orders <small>orders Black&apos;N&apos;Round places with suppliers</small></h3>
      <div className="form">
        <label>Supplier
          <select value={supplierId} onChange={(event) => setSupplierId(event.target.value)}>
            {board.suppliers.map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}
          </select>
        </label>
        <label>Product
          <select value={productId} onChange={(event) => {
            setProductId(event.target.value)
            const product = board.products.find((row) => String(row.id) === event.target.value)
            if (product) setCost(product.invoice == null ? "" : String(product.invoice))
          }}>
            {board.products.map((row) => <option key={row.id} value={row.id}>{row.brand_name} {row.size} {row.pattern}</option>)}
          </select>
        </label>
        <label>Quantity<input value={quantity} onChange={(event) => setQuantity(event.target.value)} /></label>
        <label>Unit cost<input value={cost} onChange={(event) => setCost(event.target.value)} /></label>
        <label>Expected delivery<input type="datetime-local" value={expected} onChange={(event) => setExpected(event.target.value)} /></label>
        <label>Notes<input value={notes} onChange={(event) => setNotes(event.target.value)} /></label>
      </div>
      {supplier ? <p className="note">{supplier.name} · GSTIN {supplier.gstin || "missing"} · {supplier.phone || "no phone"} · {supplier.credit_days} credit days</p> : null}
      <div className="row" style={{ marginTop: 10, gap: 8 }}>
        <button className="btn" type="button" disabled={busy} onClick={() => void add("Draft")}>Save draft</button>
        <button className="btn pri" type="button" disabled={busy} onClick={() => void add("Placed")}>Place order</button>
      </div>
      <div className="tw" style={{ marginTop: 12 }}>
        <table>
          <thead>
            <tr><th>Order</th><th>Supplier</th><th>Status</th><th className="n">Total</th><th className="n">Paid</th><th className="n">Outstanding</th><th></th></tr>
          </thead>
          <tbody>
            {orders.map((order) => (
              <tr key={order.id}>
                <td><b>{order.number}</b><div className="note">{order.lines.map((line) => `${line.size} × ${line.quantity} (${line.outstanding} left)`).join(", ")}</div></td>
                <td>{order.supplier_name}</td>
                <td>{order.status}</td>
                <td className="n">{rupees(order.total)}</td>
                <td className="n">{rupees(order.paid)}</td>
                <td className="n">{rupees(order.outstanding)}</td>
                <td>
                  {(PO_NEXT[order.status] ?? []).map((next) => (
                    <button key={next} className="btn sm" type="button" disabled={busy} onClick={() => {
                      if (busy) return
                      setBusy(true)
                      void changePurchaseStatus(order.id, next).then(onReload).catch((error: unknown) => onNotice(errorMessage(error, "Status was not changed."))).finally(() => setBusy(false))
                    }}>{next}</button>
                  ))}
                  {order.status !== "Draft" && order.status !== "Cancelled" && order.outstanding > 0 ? (
                    <>
                    <select aria-label={`Payment method for ${order.number}`} value={payModes[order.id] ?? "Bank transfer"} onChange={(event) => setPayModes((current) => ({ ...current, [order.id]: event.target.value }))}>
                      {PAYMENT_METHODS.map((mode) => <option key={mode} value={mode}>{mode}</option>)}
                    </select>
                    <button className="btn sm" type="button" disabled={busy} onClick={() => {
                      if (busy) return
                      const key = payKeys.current[order.id] ?? newKey()
                      payKeys.current[order.id] = key
                      setBusy(true)
                      void payPurchaseOrder(order.id, { idempotency_key: key, amount: order.outstanding, mode: payModes[order.id] ?? "Bank transfer", reference: "" })
                        .then(() => {
                          delete payKeys.current[order.id]
                          return onReload()
                        })
                        .catch((error: unknown) => onNotice(errorMessage(error, "Payment was not saved.")))
                        .finally(() => setBusy(false))
                    }}>Pay balance</button>
                    </>
                  ) : null}
                  {["Placed", "Confirmed by Supplier", "Partially Received", "Delayed"].includes(order.status) ? (
                    <button className="btn sm" type="button" onClick={() => onReceive(order)}>Receive</button>
                  ) : null}
                  {order.payments.map((payment) => (
                    <div key={payment.id} className="note">{payment.mode} · {rupees(payment.amount)} · {payment.paid_on}</div>
                  ))}
                  <div className="note">{order.history.map((item) => item.detail).join(" · ")}</div>
                  {order.invoices.length ? <div className="note">Invoices: {order.invoices.map((item) => item.invoice_number).join(", ")}</div> : null}
                </td>
              </tr>
            ))}
            {orders.length === 0 ? <tr><td className="empty" colSpan={7}>No purchase orders yet.</td></tr> : null}
          </tbody>
        </table>
      </div>
    </div>
  )
}

function SalesSection({
  board,
  orders,
  busy,
  setBusy,
  onReload,
  onNotice,
}: {
  board: OrderBoard
  orders: SalesOrder[]
  busy: boolean
  setBusy: (value: boolean) => void
  onReload: () => Promise<void>
  onNotice: (message: string) => void
}) {
  const [name, setName] = useState("")
  const [phone, setPhone] = useState("")
  const [customerId, setCustomerId] = useState<number | null>(null)
  const [customerQuery, setCustomerQuery] = useState("")
  const [customerMatches, setCustomerMatches] = useState<{ id: number; name: string; mobile: string | null; source_customer_id: string | null }[]>([])
  const [email, setEmail] = useState("")
  const [company, setCompany] = useState("")
  const [details, setDetails] = useState("")
  const [fulfil, setFulfil] = useState("")
  const [productId, setProductId] = useState(board.products[0] ? String(board.products[0].id) : "")
  const [quantity, setQuantity] = useState("1")
  const [price, setPrice] = useState(board.products[0] ? String(board.products[0].selling) : "")
  const [extraProduct, setExtraProduct] = useState("")
  const [notes, setNotes] = useState("")
  const saveKey = useRef(newKey())
  const mailKeys = useRef<Record<number, string>>({})
  const payKeys = useRef<Record<number, string>>({})
  const [payModes, setPayModes] = useState<Record<number, string>>({})

  async function add(sendMail: boolean) {
    if (busy) return
    if (sendMail && !EMAIL_RE.test(email.trim())) {
      onNotice("Enter a valid email address.")
      return
    }
    setBusy(true)
    try {
      const lines = [{ product_id: Number(productId), quantity: Number(quantity), unit_price: Number(price) }]
      if (extraProduct) {
        const extra = board.products.find((row) => String(row.id) === extraProduct)
        if (extra && extra.id !== Number(productId) && extra.selling != null) {
          lines.push({ product_id: extra.id, quantity: 1, unit_price: extra.selling })
        }
      }
      const saved = await createSalesOrder({
        idempotency_key: saveKey.current,
        customer_id: customerId,
        customer_name: name,
        phone,
        email,
        company_name: company,
        customer_details: details,
        fulfil_at: fulfil ? new Date(fulfil).toISOString() : null,
        notes,
        lines,
      })
      saveKey.current = newKey()
      if (sendMail) {
        const mailKey = mailKeys.current[saved.order.id] ?? newKey()
        mailKeys.current[saved.order.id] = mailKey
        try {
          const mailed = await emailSalesOrder(saved.order.id, mailKey)
          if (mailed.attempt.status !== "pending") delete mailKeys.current[saved.order.id]
          if (mailed.attempt.status === "sent") onNotice(`${saved.order.number} saved and confirmation sent.`)
          else onNotice(emailNotice(mailed.attempt.status, mailed.attempt.error))
        } catch (error: unknown) {
          onNotice(`${saved.order.number} saved. ${errorMessage(error, "The email was not sent.")}`)
        }
      } else {
        onNotice(`${saved.order.number} saved. Stock is not deducted until the order is billed.`)
      }
      await onReload()
    } catch (error: unknown) {
      onNotice(errorMessage(error, "The customer order could not be saved."))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="card">
      <h3>Customer orders <small>orders placed with Black&apos;N&apos;Round</small></h3>
      {!board.email_configured ? <p className="note">Email sending is not configured.</p> : null}
      <div className="form">
        <label>Find customer<input value={customerQuery} onChange={(event) => {
          const value = event.target.value
          setCustomerQuery(value)
          if (value.trim().length < 2 && !/^\d+$/.test(value.trim())) {
            setCustomerMatches([])
            return
          }
          void searchOrderCustomers(value.trim()).then((result) => setCustomerMatches(result.items)).catch(() => setCustomerMatches([]))
        }} placeholder="Name, customer ID, source ID, or vehicle" /></label>
        {customerMatches.length > 0 ? (
          <div className="note">
            {customerMatches.map((row) => (
              <button key={row.id} type="button" className="btn sm" onClick={() => {
                setCustomerId(row.id)
                setName(row.name)
                setPhone(row.mobile ?? "")
                setCustomerMatches([])
                setCustomerQuery(row.name)
              }}>
                {row.name}{row.source_customer_id ? ` · ${row.source_customer_id}` : ""}{row.mobile ? ` · ${row.mobile}` : " · Number unavailable"}
              </button>
            ))}
          </div>
        ) : null}
        <label>Customer name<input value={name} onChange={(event) => { setName(event.target.value); setCustomerId(null) }} /></label>
        <label>Phone<input value={phone} onChange={(event) => setPhone(event.target.value)} placeholder="Optional if the customer has no mobile" /></label>
        {customerId && !phone ? <p className="note">Number unavailable</p> : null}
        <label>Email<input value={email} onChange={(event) => setEmail(event.target.value)} /></label>
        <label>Company<input value={company} onChange={(event) => setCompany(event.target.value)} /></label>
        <label>Customer details<input value={details} onChange={(event) => setDetails(event.target.value)} /></label>
        <label>Expected fulfilment<input type="datetime-local" value={fulfil} onChange={(event) => setFulfil(event.target.value)} /></label>
        <label>Product
          <select value={productId} onChange={(event) => {
            setProductId(event.target.value)
            const product = board.products.find((row) => String(row.id) === event.target.value)
            if (product) setPrice(product.selling == null ? "" : String(product.selling))
          }}>
            {board.products.map((row) => <option key={row.id} value={row.id}>{row.brand_name} {row.size} {row.pattern}</option>)}
          </select>
        </label>
        <label>Quantity<input value={quantity} onChange={(event) => setQuantity(event.target.value)} /></label>
        <label>Selling price<input value={price} onChange={(event) => setPrice(event.target.value)} /></label>
        <label>Second product
          <select value={extraProduct} onChange={(event) => setExtraProduct(event.target.value)}>
            <option value="">None</option>
            {board.products.map((row) => <option key={row.id} value={row.id}>{row.brand_name} {row.size} {row.pattern}</option>)}
          </select>
        </label>
        <label>Notes<input value={notes} onChange={(event) => setNotes(event.target.value)} /></label>
      </div>
      <div className="row" style={{ marginTop: 10, gap: 8 }}>
        <button className="btn pri" type="button" disabled={busy} onClick={() => void add(false)}>Add Order</button>
        <button className="btn" type="button" disabled={busy} onClick={() => void add(true)}>Send Mail</button>
      </div>
      <div className="tw" style={{ marginTop: 12 }}>
        <table>
          <thead>
            <tr><th>Order</th><th>Customer</th><th>Status</th><th className="n">Total</th><th className="n">Paid</th><th className="n">Outstanding</th><th>Email</th><th></th></tr>
          </thead>
          <tbody>
            {orders.map((order) => (
              <tr key={order.id}>
                <td><b>{order.number}</b><div className="note">{order.lines.map((line) => `${line.size} × ${line.quantity}`).join(", ")}</div></td>
                <td>{order.customer_name}<div className="note">{order.phone || "Number unavailable"}{order.company_name ? ` · ${order.company_name}` : ""}</div></td>
                <td>{order.status}</td>
                <td className="n">{rupees(order.total)}</td>
                <td className="n">{rupees(order.paid)}</td>
                <td className="n">{rupees(order.outstanding)}</td>
                <td>
                  {emailLabel(order.email_status)}
                  {order.email_sent_at ? <div className="note">{order.email_sent_at}</div> : null}
                  {order.email_error ? <div className="note">{order.email_error}</div> : null}
                  {(order.emails ?? []).map((attempt) => (
                    <div key={attempt.id} className="note">
                      {emailLabel(attempt.status)} · {attempt.created_at}
                      {attempt.sent_at ? ` · sent ${attempt.sent_at}` : ""}
                    </div>
                  ))}
                </td>
                <td>
                  {(SO_NEXT[order.status] ?? []).map((next) => (
                    <button key={next} className="btn sm" type="button" disabled={busy} onClick={() => {
                      if (busy) return
                      setBusy(true)
                      void changeSalesStatus(order.id, next).then(onReload).catch((error: unknown) => onNotice(errorMessage(error, "Status was not changed."))).finally(() => setBusy(false))
                    }}>{next}</button>
                  ))}
                  {order.outstanding > 0 && order.status !== "Cancelled" ? (
                    <>
                    <select aria-label={`Payment method for ${order.number}`} value={payModes[order.id] ?? "Cash"} onChange={(event) => setPayModes((current) => ({ ...current, [order.id]: event.target.value }))}>
                      {PAYMENT_METHODS.map((mode) => <option key={mode} value={mode}>{mode}</option>)}
                    </select>
                    <button className="btn sm" type="button" disabled={busy} onClick={() => {
                      if (busy) return
                      const key = payKeys.current[order.id] ?? newKey()
                      payKeys.current[order.id] = key
                      setBusy(true)
                      void paySalesOrder(order.id, { idempotency_key: key, amount: order.outstanding, mode: payModes[order.id] ?? "Cash", reference: "" })
                        .then(() => {
                          delete payKeys.current[order.id]
                          return onReload()
                        })
                        .catch((error: unknown) => onNotice(errorMessage(error, "Payment was not saved.")))
                        .finally(() => setBusy(false))
                    }}>Pay balance</button>
                    </>
                  ) : null}
                  {order.email ? (
                    <button className="btn sm" type="button" disabled={busy || order.email_status === "pending"} onClick={() => {
                      if (busy || order.email_status === "pending") return
                      const key = mailKeys.current[order.id] ?? newKey()
                      mailKeys.current[order.id] = key
                      setBusy(true)
                      void emailSalesOrder(order.id, key).then((result) => {
                        if (result.attempt.status !== "pending") delete mailKeys.current[order.id]
                        onNotice(emailNotice(result.attempt.status, result.attempt.error))
                        return onReload()
                      }).catch((error: unknown) => onNotice(errorMessage(error, "The email was not sent."))).finally(() => setBusy(false))
                    }}>Resend</button>
                  ) : null}
                  {!order.sales_bill_id && order.outstanding === 0 && ["Ready for Delivery", "Dispatched", "Delivered"].includes(order.status) ? (
                    <button className="btn sm" type="button" disabled={busy} onClick={() => {
                      if (busy) return
                      setBusy(true)
                      void billSalesOrder(order.id).then((result) => {
                        onNotice(`Billed as ${result.bill.number}`)
                        return onReload()
                      }).catch((error: unknown) => onNotice(errorMessage(error, "The bill could not be created."))).finally(() => setBusy(false))
                    }}>Generate bill</button>
                  ) : null}
                  {order.bill_number ? <div className="note">Bill {order.bill_number}</div> : null}
                  {order.payments.map((payment) => (
                    <div key={payment.id} className="note">{payment.mode} · {rupees(payment.amount)} · {payment.paid_on}</div>
                  ))}
                  <div className="note">{order.history.map((item) => item.detail).join(" · ")}</div>
                </td>
              </tr>
            ))}
            {orders.length === 0 ? <tr><td className="empty" colSpan={8}>No customer orders yet.</td></tr> : null}
          </tbody>
        </table>
      </div>
    </div>
  )
}
