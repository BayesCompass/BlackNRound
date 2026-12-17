import { Children, isValidElement, useEffect, useMemo, useState, type ReactNode } from "react"
import { Link } from "react-router"
import { useDocumentTitle } from "../../hooks/useDocumentTitle"
import { addExpense, fetchInward, postInvoice, recordCreditNote, recordPayment } from "../../services/inward"
import type { DraftLine, ExpectedNote, InvoiceFilter, InvoiceItem, InwardBoard, InwardTab, ProductOption } from "../../types/inward"
import { errorMessage } from "../../utils/errors"
import { rupees } from "../Products/productsView"
import {
  ADD_SUPPLIER_NOTICE,
  FILE_NOTICE,
  NEW_SKU_TOAST,
  addDays,
  blankLine,
  filterInvoices,
  formatDay,
  lineCheck,
  interstate,
  lineTaxable,
  productsForSupplier,
  taxRows,
} from "./inwardView"

const TABS: { id: InwardTab; label: string }[] = [
  { id: "inv", label: "Purchase invoices" },
  { id: "cn", label: "Credit notes" },
  { id: "new", label: "New inward" },
]
const FILTERS: { id: InvoiceFilter; label: string }[] = [
  { id: "open", label: "Open" },
  { id: "Overdue", label: "Overdue" },
  { id: "Due", label: "Due" },
  { id: "Paid", label: "Paid" },
  { id: "all", label: "All" },
]
const MODES = ["Cash", "UPI", "Card", "Bank transfer", "Cheque"]

export function InwardPage() {
  useDocumentTitle("Inward & Invoices")
  const [board, setBoard] = useState<InwardBoard | null>(null)
  const [problem, setProblem] = useState<string | null>(null)
  const [denied, setDenied] = useState(false)
  const [tab, setTab] = useState<InwardTab>("inv")
  const [filter, setFilter] = useState<InvoiceFilter>("open")
  const [toast, setToast] = useState<string | null>(null)
  const [drafting, setDrafting] = useState(false)
  const [supplierId, setSupplierId] = useState("")
  const [invoiceNumber, setInvoiceNumber] = useState("")
  const [invoiceDate, setInvoiceDate] = useState(todayIso)
  const [paidNow, setPaidNow] = useState(false)
  const [lines, setLines] = useState<DraftLine[]>([])
  const [payment, setPayment] = useState<InvoiceItem | null>(null)
  const [payAmount, setPayAmount] = useState("")
  const [payMode, setPayMode] = useState("Bank transfer")
  const [payRef, setPayRef] = useState("")
  const [expenseOpen, setExpenseOpen] = useState(false)
  const [expenseHead, setExpenseHead] = useState("Staff tea & food")
  const [expenseAmount, setExpenseAmount] = useState("")
  const [expenseNote, setExpenseNote] = useState("")
  const [credit, setCredit] = useState<ExpectedNote | null>(null)
  const [creditOpen, setCreditOpen] = useState(false)
  const [creditRef, setCreditRef] = useState("")
  const [creditUse, setCreditUse] = useState("On account")

  function apply(next: InwardBoard) {
    setBoard(next)
    setProblem(null)
    if (next.message) {
      setToast(next.message)
    }
  }

  useEffect(() => {
    const controller = new AbortController()
    fetchInward()
      .then((next) => {
        if (!controller.signal.aborted) {
          setBoard(next)
        }
      })
      .catch((error: unknown) => {
        if (controller.signal.aborted) {
          return
        }
        const message = errorMessage(error, "Inward could not be loaded.")
        if (message === "You can't open this.") {
          setDenied(true)
        }
        setProblem(message)
      })
    return () => controller.abort()
  }, [])

  useEffect(() => {
    if (!toast) {
      return
    }
    const timer = window.setTimeout(() => setToast(null), 4200)
    return () => window.clearTimeout(timer)
  }, [toast])

  const supplier = board?.suppliers.find((row) => String(row.id) === supplierId)
  const choices = useMemo(
    () => productsForSupplier(board?.products ?? [], supplier?.brands ?? []),
    [board, supplier],
  )
  const ready = lines.length > 0 && lines.every((line) => line.productId)
  const preview = useMemo(
    () => previewTotals(lines, choices, interstate(board?.home_gstin ?? "", supplier?.gstin ?? "")),
    [lines, choices, board, supplier],
  )

  function startDraft() {
    const locationId = board?.locations[0] ? String(board.locations[0].id) : ""
    setDrafting(true)
    setLines([blankLine(locationId)])
    setTab("new")
  }

  function updateLine(key: string, patch: Partial<DraftLine>) {
    setLines((current) => current.map((line) => (line.key === key ? { ...line, ...patch } : line)))
  }

  async function submitInvoice() {
    if (!supplier) {
      setToast("Enter the supplier.")
      return
    }
    try {
      const next = await postInvoice({
        supplier_id: supplier.id,
        invoice_number: invoiceNumber,
        invoice_date: invoiceDate,
        paid_now: paidNow,
        lines: lines.map((line) => ({
          product_id: Number(line.productId),
          description: line.description,
          quantity: Number(line.quantity),
          rate: Number(line.rate || 0),
          trade_percent: Number(line.trade || 0),
          dot: line.dot,
          location_id: Number(line.locationId),
        })),
      })
      apply(next)
      setDrafting(false)
      setInvoiceNumber("")
      setPaidNow(false)
      setLines([])
      setTab("inv")
      setFilter("open")
    } catch (error: unknown) {
      setToast(errorMessage(error, "That invoice could not be posted."))
    }
  }

  async function submitPayment() {
    if (!payment) {
      return
    }
    try {
      apply(await recordPayment(payment.id, { amount: Number(payAmount), mode: payMode, reference: payRef }))
      setPayment(null)
    } catch (error: unknown) {
      setToast(errorMessage(error, "That payment could not be saved."))
    }
  }

  async function submitCredit() {
    if (!credit || credit.supplier_id == null) {
      setToast("Enter the supplier.")
      return
    }
    try {
      apply(
        await recordCreditNote({
          supplier_id: credit.supplier_id,
          reference: creditRef,
          reason: credit.reason,
          amount: credit.amount,
          adjustment: creditUse,
          purchase_invoice_id: creditUse === "Against invoice" ? credit.invoice_id : null,
          scheme_id: credit.scheme_id,
        }),
      )
      setCredit(null)
      setCreditOpen(false)
    } catch (error: unknown) {
      setToast(errorMessage(error, "That credit note could not be saved."))
    }
  }

  async function submitExpense() {
    try {
      apply(await addExpense({ head: expenseHead, amount: Number(expenseAmount), note: expenseNote }))
      setExpenseOpen(false)
      setExpenseAmount("")
      setExpenseNote("")
    } catch (error: unknown) {
      setToast(errorMessage(error, "That expense could not be saved."))
    }
  }

  return (
    <div className="settings">
      <div className="row" style={{ marginBottom: 14 }}>
        <span className="sp" />
        <button className="btn sm" type="button" onClick={() => setExpenseOpen(true)}>
          + Cash expense
        </button>
      </div>
      {problem && !board ? (
        <div className="card">
          <p>{denied ? "Inward & Invoices is not on this role." : problem}</p>
        </div>
      ) : null}
      {board ? (
        <>
          <div className="subtabs" role="tablist">
            {TABS.map((item) => (
              <button key={item.id} type="button" className={tab === item.id ? "on" : undefined} onClick={() => setTab(item.id)}>
                {item.label}
                {item.id === "inv" ? <span className="ct">{board.kpis.open_count} open</span> : null}
                {item.id === "cn" && board.expected_late ? <span className="ct">{board.expected_late}</span> : null}
              </button>
            ))}
          </div>
          {tab === "inv" ? <InvoiceList board={board} filter={filter} onFilter={setFilter} onPay={(invoice) => {
            setPayment(invoice)
            setPayAmount(String(Math.round(invoice.balance)))
            setPayMode("Bank transfer")
            setPayRef("")
          }} /> : null}
          {tab === "cn" ? (
            <CreditNotes
              board={board}
              onReceive={(row) => {
                setCredit({ ...row })
                setCreditRef("")
                setCreditUse(row.invoice_id ? "Against invoice" : "On account")
                setCreditOpen(true)
              }}
              onAdd={() => {
                const first = board.suppliers[0]
                setCredit({
                  supplier_id: first?.id ?? null,
                  supplier_name: first?.name ?? "",
                  brand_code: "",
                  brand_name: "",
                  reason: board.reasons[0]?.items[0]?.name ?? "Cash discount",
                  detail: "",
                  amount: 0,
                  expected_by: todayIso(),
                  late_days: 0,
                  scheme_id: null,
                  invoice_id: null,
                })
                setCreditRef("")
                setCreditUse("Against invoice")
                setCreditOpen(true)
              }}
            />
          ) : null}
          {tab === "new" ? (
            drafting ? (
              <DraftForm
                board={board}
                supplierId={supplierId}
                invoiceNumber={invoiceNumber}
                invoiceDate={invoiceDate}
                paidNow={paidNow}
                lines={lines}
                choices={choices}
                ready={ready}
                preview={preview}
                onSupplier={(value) => {
                  if (value === "new") {
                    setToast(ADD_SUPPLIER_NOTICE)
                    return
                  }
                  setSupplierId(value)
                }}
                onNumber={setInvoiceNumber}
                onDate={setInvoiceDate}
                onPaid={setPaidNow}
                onLine={updateLine}
                onAddLine={() => setLines((current) => [...current, blankLine(board.locations[0] ? String(board.locations[0].id) : "")])}
                onRemove={(key) => setLines((current) => current.filter((line) => line.key !== key))}
                onDiscard={() => {
                  setDrafting(false)
                  setLines([])
                }}
                onNotice={setToast}
                onPost={() => void submitInvoice()}
              />
            ) : (
              <div className="card">
                <h3>New inward</h3>
                <div className="drop">
                  <div>Upload the supplier invoice (PDF or photo). It is not read automatically. Check each line, pick where the stock goes, then post.</div>
                  <div className="row" style={{ justifyContent: "center" }}>
                    <label className="btn pri">
                      Upload invoice
                      <input
                        type="file"
                        accept=".pdf,image/*"
                        hidden
                        onChange={() => {
                          setToast(FILE_NOTICE)
                          startDraft()
                        }}
                      />
                    </label>
                    <button className="btn" type="button" onClick={startDraft}>
                      Enter invoice
                    </button>
                  </div>
                </div>
              </div>
            )
          ) : null}
        </>
      ) : null}
      {payment ? (
        <Modal title="Payment to supplier" onClose={() => setPayment(null)}>
          <p className="note">{payment.invoice_number} · balance {rupees(payment.balance)}</p>
          <Field label="Amount (₹)"><input id="rp-amt" inputMode="decimal" value={payAmount} onChange={(event) => setPayAmount(event.target.value)} /></Field>
          <Field label="Mode">
            <select id="rp-mode" value={payMode} onChange={(event) => setPayMode(event.target.value)}>
              {MODES.map((mode) => <option key={mode}>{mode}</option>)}
            </select>
          </Field>
          <Field label="Date"><input value={formatDay(todayIso())} readOnly /></Field>
          <Field label="Reference (UTR / cheque no.)"><input id="rp-ref" value={payRef} placeholder="optional" onChange={(event) => setPayRef(event.target.value)} /></Field>
          <button className="btn pri" type="button" onClick={() => void submitPayment()}>Record payment</button>
        </Modal>
      ) : null}
      {expenseOpen ? (
        <Modal title="Cash expense" onClose={() => setExpenseOpen(false)}>
          <Field label="Head">
            <select id="ex-head" value={expenseHead} onChange={(event) => setExpenseHead(event.target.value)}>
              {(board?.expense_heads ?? ["Staff tea & food"]).map((head) => <option key={head}>{head}</option>)}
            </select>
          </Field>
          <Field label="Amount (₹)"><input id="ex-amt" inputMode="numeric" value={expenseAmount} onChange={(event) => setExpenseAmount(event.target.value)} /></Field>
          <Field label="Note"><input id="ex-note" value={expenseNote} placeholder="optional" onChange={(event) => setExpenseNote(event.target.value)} /></Field>
          <button className="btn pri" type="button" onClick={() => void submitExpense()}>Add expense</button>
        </Modal>
      ) : null}
      {creditOpen && credit ? (
        <Modal title="Record a credit note" onClose={() => setCreditOpen(false)}>
          <Field label="Supplier">
            <select
              id="cn-sup"
              value={credit.supplier_id ?? ""}
              onChange={(event) => setCredit({ ...credit, supplier_id: Number(event.target.value) })}
            >
              {(board?.suppliers ?? []).map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}
            </select>
          </Field>
          <Field label="Reason">
            <select id="cn-why" value={credit.reason} onChange={(event) => setCredit({ ...credit, reason: event.target.value })}>
              {(board?.reasons ?? []).map((group) => (
                <optgroup key={group.group} label={group.group}>
                  {group.items.map((item) => <option key={item.name}>{item.name}</option>)}
                </optgroup>
              ))}
            </select>
          </Field>
          <Field label="Brand’s credit note no.">
            <input id="cn-ref" value={creditRef} placeholder="e.g. MRF/CN/4521" onChange={(event) => setCreditRef(event.target.value)} />
          </Field>
          <Field label="Against invoice">
            <select
              id="cn-inv"
              value={credit.invoice_id ?? ""}
              onChange={(event) => setCredit({ ...credit, invoice_id: event.target.value ? Number(event.target.value) : null })}
            >
              <option value="">None</option>
              {(board?.invoices ?? []).filter((row) => row.supplier_id === credit.supplier_id).map((row) => (
                <option key={row.id} value={row.id}>{row.invoice_number}</option>
              ))}
            </select>
          </Field>
          <Field label="Amount (₹, incl. GST if any)">
            <input id="cn-amt" inputMode="decimal" value={credit.amount || ""} onChange={(event) => setCredit({ ...credit, amount: Number(event.target.value) })} />
          </Field>
          <Field label="Use it as">
            <select id="cn-adj" value={creditUse} onChange={(event) => setCreditUse(event.target.value)}>
              <option>Against invoice</option>
              <option>On account</option>
            </select>
          </Field>
          <button className="btn pri" type="button" onClick={() => void submitCredit()}>Save credit note</button>
        </Modal>
      ) : null}
      {toast ? <div className="toast" role="status">{toast}</div> : null}
    </div>
  )
}

function InvoiceList({
  board,
  filter,
  onFilter,
  onPay,
}: {
  board: InwardBoard
  filter: InvoiceFilter
  onFilter: (filter: InvoiceFilter) => void
  onPay: (invoice: InvoiceItem) => void
}) {
  const rows = filterInvoices(board.invoices, filter)
  return (
    <>
      <div className="kpis">
        <Kpi label="Open balance" value={rupees(board.kpis.open_balance)} note={`${board.kpis.open_count} invoices`} />
        <Kpi label="Overdue" value={rupees(board.kpis.overdue_balance)} note={`${board.kpis.overdue_count} invoices`} />
        <Kpi label="Due in 7 days" value={rupees(board.kpis.due_soon_balance)} note={`${board.kpis.due_soon_count} invoices`} />
        <Kpi label="Cash discount if paid now" value={rupees(board.kpis.cash_discount)} note={`${board.kpis.cash_discount_count} invoices still inside 7 days`} />
      </div>
      <div className="row" style={{ marginBottom: 10 }}>
        <div className="seg">
          {FILTERS.map((item) => (
            <button key={item.id} type="button" className={filter === item.id ? "on" : undefined} onClick={() => onFilter(item.id)}>
              {item.label}
            </button>
          ))}
        </div>
      </div>
      <div className="card">
        <div className="tw">
          <table>
            <thead>
              <tr>
                <th>Supplier</th><th>Invoice</th><th>Date</th><th>Received at</th>
                <th className="n">Tyres</th><th className="n">Amount</th><th>Due</th>
                <th className="n">Paid</th><th className="n">Balance</th><th>Status</th><th></th>
              </tr>
            </thead>
            <tbody>
              {rows.map((invoice) => (
                <tr key={invoice.id}>
                  <td><b>{invoice.supplier_name}</b><div className="note">{invoice.brand_name}</div></td>
                  <td>{invoice.invoice_number}</td>
                  <td>{formatDay(invoice.invoice_date)}</td>
                  <td>{invoice.location_name}</td>
                  <td className="n">{invoice.quantity}</td>
                  <td className="n">{rupees(invoice.total)}</td>
                  <td>
                    {formatDay(invoice.due_date)}
                    {invoice.prompt_save > 0 ? <div className="note">Pay by {formatDay(addDays(invoice.invoice_date, 7))}: save {rupees(invoice.prompt_save)}</div> : null}
                  </td>
                  <td className="n">{rupees(invoice.paid)}</td>
                  <td className="n">{rupees(invoice.balance)}</td>
                  <td><span className={`pill ${invoice.status === "Paid" ? "p-slate" : invoice.status === "Overdue" ? "p-red" : "p-amber"}`}>{invoice.status}</span></td>
                  <td>
                    {invoice.status === "Paid" ? <span className="note">{invoice.paid_on ? formatDay(invoice.paid_on) : ""}</span> : (
                      <button className="btn sm" type="button" onClick={() => onPay(invoice)}>Record payment</button>
                    )}
                  </td>
                </tr>
              ))}
              {rows.length === 0 ? <tr><td className="empty" colSpan={11}>No invoices in this list.</td></tr> : null}
            </tbody>
          </table>
        </div>
        {board.invoices.length > 50 ? <p className="note">Showing 50.</p> : null}
      </div>
    </>
  )
}

function CreditNotes({
  board,
  onReceive,
  onAdd,
}: {
  board: InwardBoard
  onReceive: (row: ExpectedNote) => void
  onAdd: () => void
}) {
  const toCome = board.expected.reduce((sum, row) => sum + row.amount, 0)
  const late = board.expected.filter((row) => row.late_days > 0)
  const lateAmount = late.reduce((sum, row) => sum + row.amount, 0)
  const received = board.credit_notes.reduce((sum, row) => sum + row.amount, 0)
  return (
    <>
      <div className="row" style={{ marginBottom: 14 }}>
        <span className="note">Credit notes brands and distributors send us. They go to Tally as Debit Notes.</span>
        <span className="sp" />
        <button className="btn pri" type="button" onClick={onAdd}>+ Credit note</button>
      </div>
      <div className="kpis">
        <Kpi label="To come" value={rupees(toCome)} note={`${board.expected.length} credit notes expected`} />
        <Kpi label="Late" value={rupees(lateAmount)} note={`${late.length} past the expected date`} />
        <Kpi label="Received" value={rupees(received)} note={`${board.credit_notes.length} credit notes`} />
        <Kpi label="Kept on account" value={rupees(board.kept_on_account)} note="to set off against the next payment" />
      </div>
      <div className="card">
        <h3>Expected from brands <small>record each one when it arrives</small></h3>
        <div className="tw">
          <table>
            <thead><tr><th>Brand</th><th>For</th><th className="n">Amount</th><th>Expected by</th><th></th></tr></thead>
            <tbody>
              {board.expected.slice(0, 12).map((row) => (
                <tr key={`${row.scheme_id ?? "x"}-${row.invoice_id ?? "y"}-${row.reason}`}>
                  <td><b>{row.brand_name}</b><div className="note">{row.supplier_name}</div></td>
                  <td>{row.reason}<div className="note">{row.detail}</div></td>
                  <td className="n"><b>{rupees(row.amount)}</b></td>
                  <td>{formatDay(row.expected_by)}{row.late_days > 0 ? <div className="note">{row.late_days} days late</div> : null}</td>
                  <td><button className="btn sm" type="button" onClick={() => onReceive(row)}>Received</button></td>
                </tr>
              ))}
              {board.expected.length === 0 ? <tr><td className="empty" colSpan={5}>Nothing pending.</td></tr> : null}
            </tbody>
          </table>
        </div>
      </div>
      <div className="card">
        <h3>Credit notes received</h3>
        <div className="tw">
          <table>
            <thead>
              <tr><th>Date</th><th>Brand note no.</th><th>Supplier</th><th>Reason</th><th>Against</th><th className="n">Taxable</th><th className="n">GST</th><th className="n">Amount</th><th>Used as</th></tr>
            </thead>
            <tbody>
              {board.credit_notes.slice(0, 12).map((row) => (
                <tr key={row.id}>
                  <td>{formatDay(row.note_date)}</td>
                  <td>{row.reference}</td>
                  <td>{row.supplier_name}</td>
                  <td>{row.reason}</td>
                  <td>{row.against}</td>
                  <td className="n">{row.taxable ? rupees(row.taxable) : "—"}</td>
                  <td className="n">{row.gst ? rupees(row.gst) : "—"}</td>
                  <td className="n"><b>{rupees(row.amount)}</b></td>
                  <td><span className={`pill ${row.adjustment === "On account" ? "p-amber" : "p-blue"}`}>{row.adjustment}</span></td>
                </tr>
              ))}
              {board.credit_notes.length === 0 ? <tr><td className="empty" colSpan={9}>None recorded yet.</td></tr> : null}
            </tbody>
          </table>
        </div>
      </div>
    </>
  )
}

function DraftForm(props: {
  board: InwardBoard
  supplierId: string
  invoiceNumber: string
  invoiceDate: string
  paidNow: boolean
  lines: DraftLine[]
  choices: ProductOption[]
  ready: boolean
  preview: { taxable: number; gst: number; total: number; label: string }
  onSupplier: (value: string) => void
  onNumber: (value: string) => void
  onDate: (value: string) => void
  onPaid: (value: boolean) => void
  onLine: (key: string, patch: Partial<DraftLine>) => void
  onAddLine: () => void
  onRemove: (key: string) => void
  onDiscard: () => void
  onNotice: (message: string) => void
  onPost: () => void
}) {
  const supplier = props.board.suppliers.find((row) => String(row.id) === props.supplierId)
  const credit = supplier?.credit_days ?? 30
  const due = addDays(props.invoiceDate, credit)
  return (
    <div className="card">
      <h3>Check and post <small>entered in the shop</small><span className="sp" /><button className="btn ghost sm" type="button" onClick={props.onDiscard}>Discard</button></h3>
      <div className="form">
        <Field label="Supplier" wide>
          <select id="iw-sup" value={props.supplierId} onChange={(event) => props.onSupplier(event.target.value)}>
            <option value="">— choose supplier —</option>
            {props.board.suppliers.map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}
            <option value="new">+ Add new supplier</option>
          </select>
          <span className="note">New suppliers are added under <Link to="/settings">Settings</Link>.</span>
        </Field>
        <Field label="Invoice no."><input id="iw-no" value={props.invoiceNumber} onChange={(event) => props.onNumber(event.target.value)} /></Field>
        <Field label="Date"><input id="iw-date" type="date" value={props.invoiceDate} onChange={(event) => props.onDate(event.target.value)} /></Field>
        <Field label="Supplier GSTIN"><input id="iw-gst" value={supplier?.gstin ?? ""} readOnly /></Field>
        <Field label="Credit days"><input value={credit} readOnly /></Field>
      </div>
      <div className="row" style={{ gap: 10, marginTop: 10 }}>
        <span className="note">Paid to supplier?</span>
        <div className="seg">
          <button type="button" className={props.paidNow ? undefined : "on"} onClick={() => props.onPaid(false)}>Not paid · due {formatDay(due)}</button>
          <button type="button" className={props.paidNow ? "on" : undefined} onClick={() => props.onPaid(true)}>Paid</button>
        </div>
      </div>
      <div className="tw" style={{ marginTop: 12 }}>
        <table>
          <thead>
            <tr>
              <th>As on invoice</th><th>Our SKU</th><th className="n">Qty</th><th className="n">Rate</th>
              <th className="n">Trade %</th><th>DOT</th><th>Put stock in</th><th>Check</th><th></th>
            </tr>
          </thead>
          <tbody>
            {props.lines.map((line) => {
              const product = props.choices.find((row) => String(row.id) === line.productId)
              const check = lineCheck(product, Number(line.rate || 0))
              return (
                <tr key={line.key}>
                  <td><input id={`iw-text-${line.key}`} className="cell" style={{ width: 140 }} aria-label="As on invoice" value={line.description} onChange={(event) => props.onLine(line.key, { description: event.target.value })} /></td>
                  <td>
                    <select
                      id={`iw-sku-${line.key}`}
                      className="cell"
                      style={{ width: 170 }}
                      aria-label="Our SKU"
                      value={line.productId}
                      onChange={(event) => {
                        if (event.target.value === "NEW") {
                          props.onNotice(NEW_SKU_TOAST)
                          return
                        }
                        const next = props.choices.find((row) => String(row.id) === event.target.value)
                        props.onLine(line.key, {
                          productId: event.target.value,
                          rate: next && !line.rate ? String(next.invoice) : line.rate,
                          trade: next ? String(next.trade_percent) : line.trade,
                        })
                      }}
                    >
                      <option value="">— choose —</option>
                      {props.choices.map((row) => <option key={row.id} value={row.id}>{row.size} {row.pattern}</option>)}
                      <option value="NEW">+ New SKU</option>
                    </select>
                  </td>
                  <td><input className="cell n" aria-label="Qty" value={line.quantity} onChange={(event) => props.onLine(line.key, { quantity: event.target.value })} /></td>
                  <td><input className="cell n" aria-label="Rate" value={line.rate} onChange={(event) => props.onLine(line.key, { rate: event.target.value })} /></td>
                  <td><input className="cell n" aria-label="Trade percent" value={line.trade} onChange={(event) => props.onLine(line.key, { trade: event.target.value })} /></td>
                  <td><input className="cell" aria-label="DOT" placeholder="38/26" value={line.dot} onChange={(event) => props.onLine(line.key, { dot: event.target.value })} /></td>
                  <td>
                    <select className="cell" aria-label="Put stock in" value={line.locationId} onChange={(event) => props.onLine(line.key, { locationId: event.target.value })}>
                      {props.board.locations.map((row) => <option key={row.id} value={row.id}>{row.name}</option>)}
                    </select>
                  </td>
                  <td><span className={`pill p-${check.tone}`}>{check.label}</span></td>
                  <td>{props.lines.length > 1 ? <button className="btn ghost sm" type="button" onClick={() => props.onRemove(line.key)}>Remove</button> : null}</td>
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>
      <div className="row" style={{ marginTop: 8 }}>
        <button className="btn sm" type="button" onClick={props.onAddLine}>Add a line</button>
      </div>
      <div className="row" style={{ marginTop: 12 }}>
        <span>Taxable {rupees(props.preview.taxable)} · {props.preview.label} · <b>Total {rupees(props.preview.total)}</b> · due {formatDay(due)}</span>
        <span className="sp" />
        {props.ready ? null : <span className="note">Map every line before posting.</span>}
        <button className="btn pri" type="button" disabled={!props.ready} onClick={props.onPost}>Post inward</button>
      </div>
    </div>
  )
}

function previewTotals(lines: DraftLine[], products: ProductOption[], interstate: boolean) {
  const parts = lines.map((line) => {
    const product = products.find((row) => String(row.id) === line.productId)
    return {
      rate: product?.gst_rate ?? 0,
      taxable: lineTaxable(Number(line.quantity || 0), Number(line.rate || 0), Number(line.trade || 0)),
    }
  })
  const rows = taxRows(parts)
  const taxable = parts.reduce((sum, part) => sum + part.taxable, 0)
  const gst = rows.reduce((sum, row) => sum + row.gst, 0)
  const label = rows.map((row) => `${interstate ? "IGST" : "GST"} ${row.rate}% ${rupees(row.gst)}`).join(" · ") || "GST ₹0"
  return { taxable, gst, total: taxable + gst, label }
}

function Kpi({ label, value, note }: { label: string; value: string; note: string }) {
  return (
    <div className="kpi">
      <span className="note">{label}</span>
      <div className="v">{value}</div>
      <div className="s">{note}</div>
    </div>
  )
}

function Modal({ title, onClose, children }: { title: string; onClose: () => void; children: ReactNode }) {
  return (
    <div className="modal">
      <div className="box" role="dialog" aria-label={title}>
        <div className="row">
          <h2 style={{ margin: 0, fontFamily: "var(--font-display)" }}>{title}</h2>
          <span className="sp" />
          <button className="btn" type="button" onClick={onClose}>Close</button>
        </div>
        <div className="form" style={{ marginTop: 14 }}>{children}</div>
      </div>
    </div>
  )
}

function Field({ label, children, wide = false }: { label: string; children: ReactNode; wide?: boolean }) {
  const first = Children.toArray(children)[0]
  const id = isValidElement<{ id?: unknown }>(first) && typeof first.props.id === "string" ? first.props.id : undefined
  return (
    <div className="f" style={wide ? { gridColumn: "span 2" } : undefined}>
      <label htmlFor={id}>{label}</label>
      {children}
    </div>
  )
}

function todayIso(): string {
  const now = new Date()
  const month = String(now.getMonth() + 1).padStart(2, "0")
  const day = String(now.getDate()).padStart(2, "0")
  return `${now.getFullYear()}-${month}-${day}`
}
