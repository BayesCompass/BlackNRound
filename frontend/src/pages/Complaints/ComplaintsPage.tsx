import { useEffect, useState } from "react"
import { useDocumentTitle } from "../../hooks/useDocumentTitle"
import { fetchComplaints, lookupCustomer, saveComplaint, searchComplaintCustomers, updateComplaint } from "../../services/complaints"
import type { ComplaintBoard } from "../../types/complaints"
import { errorMessage } from "../../utils/errors"
import { shortDate } from "../Billing/billingMath"

const REASONS = ["Cut or bulge", "Early wear", "Uneven wear", "Puncture", "Vibration", "Noise", "Defect", "Other"]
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
  const [brand, setBrand] = useState("MRF")
  const [size, setSize] = useState("185/65 R15")
  const [reason, setReason] = useState(REASONS[0])
  const [note, setNote] = useState("")
  const [resolution, setResolution] = useState<Record<number, string>>({})
  const [busy, setBusy] = useState(false)

  function apply(next: ComplaintBoard) {
    setBoard(next)
    if (next.brands[0] && !next.brands.some((row) => row.code === brand)) {
      setBrand(next.brands[0].code)
    }
    if (next.sizes[0] && !next.sizes.includes(size)) {
      setSize(next.sizes[0])
    }
  }

  useEffect(() => {
    const controller = new AbortController()
    fetchComplaints()
      .then((next) => {
        if (controller.signal.aborted) return
        setBoard(next)
        if (next.brands[0]) setBrand(next.brands[0].code)
        if (next.sizes[0]) setSize(next.sizes[0])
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
      return
    }
    try {
      const customer = await lookupCustomer(digits)
      const vehicle = customer.vehicles[0]?.vehicle_no
      setFilled([customer.name, vehicle].filter(Boolean).join(" · "))
    } catch {
      setFilled("Walk-in")
    }
  }

  async function save() {
    setBusy(true)
    setProblem(null)
    try {
      const next = await saveComplaint({ customer_id: customerId, phone, brand_code: brand, size, reason, note })
      apply(next)
      setToast("Complaint saved")
      setPhone("")
      setCustomerId(null)
      setCustomerQuery("")
      setFilled("")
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
              <label htmlFor="c-brand">Brand</label>
              <select id="c-brand" value={brand} onChange={(event) => setBrand(event.target.value)}>
                {board.brands.map((row) => (
                  <option key={row.code} value={row.code}>
                    {row.name}
                  </option>
                ))}
              </select>
            </div>
            <div className="f">
              <label htmlFor="c-size">Size</label>
              <select id="c-size" value={size} onChange={(event) => setSize(event.target.value)}>
                {(board.sizes.length ? board.sizes : [size]).map((item) => (
                  <option key={item}>{item}</option>
                ))}
              </select>
            </div>
          </div>
          {filled ? <p className="note">{filled}</p> : null}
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
            <button type="button" className="btn pri" disabled={busy} onClick={() => void save()}>
              Save complaint
            </button>
            <span className="note">Track each complaint until it is resolved.</span>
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
                  <th>Brand</th>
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
                    <td>{board.brands.find((brandRow) => brandRow.code === row.brand_code)?.name ?? row.brand_code}</td>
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
