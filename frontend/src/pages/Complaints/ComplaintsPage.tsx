import { useEffect, useState } from "react"
import { useDocumentTitle } from "../../hooks/useDocumentTitle"
import { fetchComplaintPurchaseHistory, fetchComplaints, saveComplaint, searchComplaintCustomers, updateComplaint } from "../../services/complaints"
import type { PurchaseHistory } from "../../types/billing"
import type { ComplaintBoard } from "../../types/complaints"
import { errorMessage } from "../../utils/errors"
import { shortDate } from "../Billing/billingMath"

const REASONS = ["Cut or bulge", "Early wear", "Uneven wear", "Puncture", "Vibration", "Noise", "Defect", "Other"]

function tyrePurchaseLabel(lines: { quantity: number }[]): string {
  const tyres = lines.reduce((sum, line) => sum + line.quantity, 0)
  const lineWord = lines.length === 1 ? "tyre line" : "tyre lines"
  const tyreWord = tyres === 1 ? "tyre" : "tyres"
  return `${lines.length} ${lineWord} · ${tyres} ${tyreWord}`
}
const STATUSES = ["Open", "Sent to brand", "Resolved"]

export function ComplaintsPage() {
  useDocumentTitle("Complaints")
  const [board, setBoard] = useState<ComplaintBoard | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const [toast, setToast] = useState<string | null>(null)
  const [phone, setPhone] = useState("")
  const [customerId, setCustomerId] = useState<number | null>(null)
  const [customerQuery, setCustomerQuery] = useState("")
  const [customerMatches, setCustomerMatches] = useState<{ id: number; name: string; mobile: string | null; source_customer_id: string | null }[]>([])
  const [filled, setFilled] = useState("")
  const [history, setHistory] = useState<PurchaseHistory | null>(null)
  const [historyNote, setHistoryNote] = useState<string | null>(null)
  const [billId, setBillId] = useState<number | null>(null)
  const [lineId, setLineId] = useState<number | null>(null)
  const [reason, setReason] = useState(REASONS[0])
  const [note, setNote] = useState("")
  const [resolution, setResolution] = useState<Record<number, string>>({})
  const [busy, setBusy] = useState(false)

  function apply(next: ComplaintBoard) {
    setBoard(next)
  }

  const selectedBill = history?.bills.find((bill) => bill.id === billId) ?? null
  const selectedLine = selectedBill?.lines.find((line) => line.id === lineId) ?? null

  async function loadHistory(params: { customer_id?: number; phone?: string }) {
    setHistory(null)
    setBillId(null)
    setLineId(null)
    setHistoryNote("Looking up invoices…")
    try {
      const next = await fetchComplaintPurchaseHistory({ ...params, page: 1, page_size: 100 })
      setHistory(next)
      setCustomerId(next.customer.id)
      setPhone(next.customer.mobile ?? "")
      const vehicle = next.customer.vehicles[0]?.vehicle_no
      setFilled([next.customer.name, vehicle].filter(Boolean).join(" · "))
      setHistoryNote(next.total === 0 ? "This customer has no invoices." : next.total > next.bills.length ? `Showing ${next.bills.length} of ${next.total} invoices.` : null)
    } catch (error) {
      setCustomerId(null)
      setFilled("")
      setHistoryNote(errorMessage(error, "Purchase history could not be loaded."))
    }
  }

  useEffect(() => {
    const controller = new AbortController()
    fetchComplaints()
      .then((next) => {
        if (controller.signal.aborted) return
        setBoard(next)
      })
      .catch((error: unknown) => {
        if (!controller.signal.aborted) setProblem(errorMessage(error, "Complaints could not be loaded."))
      })
    return () => controller.abort()
  }, [])

  async function onPhone(value: string) {
    setPhone(value)
    const digits = value.replace(/\D/g, "")
    if (digits.length !== 10) {
      setFilled("")
      setHistory(null)
      setHistoryNote(null)
      setBillId(null)
      setLineId(null)
      return
    }
    await loadHistory({ phone: digits })
  }

  async function save() {
    if (customerId == null || billId == null || lineId == null) {
      setProblem("Select the customer, invoice, and tyre before saving.")
      return
    }
    setBusy(true)
    setProblem(null)
    try {
      const next = await saveComplaint({
        customer_id: customerId,
        phone,
        sales_bill_id: billId,
        sales_bill_line_id: lineId,
        reason,
        note,
      })
      apply(next)
      setToast("Complaint saved")
      setPhone("")
      setCustomerId(null)
      setCustomerQuery("")
      setFilled("")
      setHistory(null)
      setHistoryNote(null)
      setBillId(null)
      setLineId(null)
      setNote("")
    } catch (error) {
      setProblem(errorMessage(error, "The complaint could not be saved."))
    } finally {
      setBusy(false)
    }
  }

  async function changeStatus(id: number, status: string) {
    setBusy(true)
    try {
      const next = await updateComplaint(id, { status, resolution: resolution[id] || undefined })
      apply(next)
      setToast(`Complaint marked ${status.toLowerCase()}`)
    } catch (error) {
      setProblem(errorMessage(error, "The complaint could not be updated."))
    } finally {
      setBusy(false)
    }
  }

  if (problem && !board) return <p className="note">{problem}</p>
  if (!board) return <p className="note">Loading complaints…</p>

  return (
    <div>
      {toast ? <p className="note">{toast}</p> : null}
      {problem ? <p className="note">{problem}</p> : null}
      <div className="kpis">
        <div className="kpi">
          <div className="lbl">Open</div>
          <b>{board.open}</b>
          <div className="note">not yet sent to the brand</div>
        </div>
        <div className="kpi">
          <div className="lbl">Sent to brand</div>
          <b>{board.sent_to_brand}</b>
          <div className="note">waiting for the brand</div>
        </div>
        <div className="kpi">
          <div className="lbl">Resolved</div>
          <b>{board.resolved}</b>
          <div className="note">closed</div>
        </div>
      </div>
      <div className="grid items-start gap-4 lg:grid-cols-2">
        <section className="card">
          <h3>
            Register a complaint <small>takes 20 seconds</small>
          </h3>
          <div className="form">
            <div className="f">
              <label htmlFor="c-find">Find customer</label>
              <input id="c-find" placeholder="Name, customer ID, source ID, or vehicle" value={customerQuery} onChange={(event) => {
                const value = event.target.value
                setCustomerQuery(value)
                if (value.trim().length < 2 && !/^\d+$/.test(value.trim())) {
                  setCustomerMatches([])
                  return
                }
                void searchComplaintCustomers(value.trim()).then((result) => setCustomerMatches(result.items)).catch(() => setCustomerMatches([]))
              }} />
            </div>
            {customerMatches.length > 0 ? (
              <div className="note">
                {customerMatches.map((row) => (
                  <button key={row.id} type="button" className="btn sm" onClick={() => {
                    setCustomerId(row.id)
                    setPhone(row.mobile ?? "")
                    setFilled(`${row.name}${row.mobile ? "" : " · Number unavailable"}`)
                    setCustomerMatches([])
                    setCustomerQuery(row.name)
                    void loadHistory({ customer_id: row.id })
                  }}>
                    {row.name}{row.source_customer_id ? ` · ${row.source_customer_id}` : ""}{row.mobile ? ` · ${row.mobile}` : " · Number unavailable"}
                  </button>
                ))}
              </div>
            ) : null}
            <div className="f">
              <label htmlFor="c-phone">Customer phone</label>
              <input id="c-phone" inputMode="tel" placeholder="Optional if the customer has no mobile" value={phone} onChange={(event) => { setCustomerId(null); void onPhone(event.target.value) }} />
            </div>
            <div className="f">
              <label htmlFor="c-invoice">Invoice</label>
              <select
                id="c-invoice"
                value={billId ?? ""}
                disabled={!history || history.bills.length === 0}
                onChange={(event) => {
                  const next = event.target.value ? Number(event.target.value) : null
                  setBillId(next)
                  setLineId(null)
                }}
              >
                <option value="">Select an invoice</option>
                {(history?.bills ?? []).map((bill) => (
                  <option key={bill.id} value={bill.id}>
                    {bill.number} · {bill.date} · {bill.service_only ? "Service only" : tyrePurchaseLabel(bill.lines)}
                  </option>
                ))}
              </select>
            </div>
          </div>
          {filled ? <p className="note">{filled}</p> : null}
          {historyNote ? <p className="note">{historyNote}</p> : null}
          {selectedBill ? (
            <div className="f" style={{ marginTop: 10 }}>
              <label>Tyre on this invoice</label>
              {selectedBill.service_only || selectedBill.lines.length === 0 ? (
                <p className="note">This invoice has no tyre purchase and cannot be used for a tyre complaint.</p>
              ) : (
                <div className="chips">
                  {selectedBill.lines.map((line) => (
                    <button
                      key={line.id}
                      type="button"
                      className={`chip${lineId === line.id ? " on" : ""}`}
                      onClick={() => setLineId(line.id)}
                    >
                      {line.brand_name} {line.pattern} {line.size} · qty {line.quantity}
                    </button>
                  ))}
                </div>
              )}
            </div>
          ) : null}
          {selectedLine ? (
            <p className="note">
              {selectedLine.brand_name} · {selectedLine.pattern} · {selectedLine.size}
            </p>
          ) : null}
          <div className="f" style={{ marginTop: 10 }}>
            <label>Reason</label>
            <div className="chips">
              {REASONS.map((item) => (
                <button key={item} type="button" className={`chip${reason === item ? " on" : ""}`} onClick={() => setReason(item)}>
                  {item}
                </button>
              ))}
            </div>
          </div>
          <div className="f" style={{ marginTop: 10 }}>
            <label htmlFor="c-note">Note (optional)</label>
            <input id="c-note" placeholder="e.g. bulge on outer sidewall" value={note} onChange={(event) => setNote(event.target.value)} />
          </div>
          <div className="row" style={{ marginTop: 12 }}>
            <button type="button" className="btn pri" disabled={busy || lineId == null} onClick={() => void save()}>
              Save complaint
            </button>
            <span className="note">Select the invoice and tyre that were sold. Track each complaint until it is resolved.</span>
          </div>
        </section>
        <section className="card">
          <h3>
            Complaints per 100 tyres sold <small>Last 12 months</small>
          </h3>
          {!board.sales_recorded ? (
            <p className="note">No tyre sales in the last 12 months.</p>
          ) : (
            <div>
              {board.rates.map((row) => (
                <div key={row.brand_code} className="row" style={{ marginTop: 6 }}>
                  <span>{row.brand_name}</span>
                  <span className="sp" />
                  <span>
                    {row.per_100 == null ? "—" : row.per_100.toFixed(2)} <span className="note">({row.complaints})</span>
                  </span>
                </div>
              ))}
            </div>
          )}
        </section>
      </div>
      <section className="card" style={{ marginTop: 16 }}>
        <h3>
          Complaint register <small>{board.items.length} in the last 12 months</small>
        </h3>
        {board.items.length === 0 ? (
          <p className="note">No complaints in the last 12 months.</p>
        ) : (
          <div className="tw">
            <table>
              <thead>
                <tr>
                  <th>Date</th>
                  <th>Customer</th>
                  <th>Phone</th>
                  <th>Vehicle</th>
                  <th>Invoice</th>
                  <th>Brand</th>
                  <th>Pattern</th>
                  <th>Size</th>
                  <th>Reason</th>
                  <th>Note</th>
                  <th>Status</th>
                </tr>
              </thead>
              <tbody>
                {board.items.map((row) => (
                  <tr key={row.id}>
                    <td>{shortDate(row.date)}</td>
                    <td>{row.customer}</td>
                    <td>{row.phone || "Number unavailable"}</td>
                    <td>{row.vehicle}</td>
                    <td>{row.invoice_number || "—"}</td>
                    <td>{board.brands.find((brandRow) => brandRow.code === row.brand_code)?.name ?? row.brand_code}</td>
                    <td>{row.pattern || "—"}</td>
                    <td>{row.size}</td>
                    <td>{row.reason}</td>
                    <td>
                      {row.note}
                      {row.resolution ? <div className="note">{row.resolution}</div> : null}
                    </td>
                    <td>
                      <select className="cell" value={row.status} disabled={busy} onChange={(event) => void changeStatus(row.id, event.target.value)}>
                        {STATUSES.map((status) => (
                          <option key={status}>{status}</option>
                        ))}
                      </select>
                      {row.status !== "Resolved" ? (
                        <input
                          aria-label={`Resolution for complaint ${row.id}`}
                          placeholder="Resolution"
                          value={resolution[row.id] ?? ""}
                          onChange={(event) => setResolution((current) => ({ ...current, [row.id]: event.target.value }))}
                        />
                      ) : null}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  )
}
