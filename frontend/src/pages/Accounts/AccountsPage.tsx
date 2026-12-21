import { useCallback, useEffect, useState } from "react"
import { useDocumentTitle } from "../../hooks/useDocumentTitle"
import { fetchGstSummary, saveGstSummary } from "../../services/accounts"
import type { GstSummary } from "../../types/accounts"
import { errorMessage } from "../../utils/errors"
import { EMAIL_RE, inr } from "../Settings/reference"

type Tab = "gst" | "tx"

function rupees(value: string): string {
  return inr(Number(value))
}

function taxCell(value: string): string {
  return Number(value) === 0 ? "" : rupees(value)
}

export function AccountsPage() {
  useDocumentTitle("Accounts & GST")
  const [tab, setTab] = useState<Tab>("gst")
  const [summary, setSummary] = useState<GstSummary | null>(null)
  const [period, setPeriod] = useState<string | undefined>(undefined)
  const [caName, setCaName] = useState("")
  const [caEmail, setCaEmail] = useState("")
  const [loading, setLoading] = useState(true)
  const [problem, setProblem] = useState<string | null>(null)
  const [notice, setNotice] = useState("")

  const load = useCallback(async (nextPeriod?: string) => {
    setLoading(true)
    setProblem(null)
    try {
      const body = await fetchGstSummary(nextPeriod)
      setSummary(body)
      setPeriod(body.period.key)
      setCaName(body.ca_name)
      setCaEmail(body.ca_email)
    } catch (error: unknown) {
      setProblem(errorMessage(error, "GST summary could not be loaded."))
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void load()
  }, [load])

  async function save(filing: "Monthly" | "Quarterly", name: string, email: string, reloadPeriod?: string) {
    const mail = email.trim()
    if (mail && !EMAIL_RE.test(mail)) {
      setNotice("That email doesn’t look right.")
      return
    }
    try {
      const saved = await saveGstSummary({ gst_filing: filing, ca_name: name.trim(), ca_email: mail })
      setSummary(saved)
      setCaName(saved.ca_name)
      setCaEmail(saved.ca_email)
      if (filing !== summary?.filing) {
        setPeriod(saved.period.key)
      } else if (reloadPeriod && reloadPeriod !== saved.period.key) {
        await load(reloadPeriod)
      }
      setNotice("")
    } catch (error: unknown) {
      setNotice(errorMessage(error, "GST details were not saved."))
    }
  }

  const b2bShown = summary?.b2b.slice(0, 15) ?? []
  const openWord = summary?.filing === "Quarterly" ? "quarter" : "month"

  return (
    <div className="accounts">
      <div className="subtabs">
        <button type="button" className={tab === "gst" ? "on" : undefined} onClick={() => setTab("gst")}>
          GST
        </button>
        <button type="button" className={tab === "tx" ? "on" : undefined} onClick={() => setTab("tx")}>
          Tally Export
        </button>
      </div>
      {tab === "tx" ? (
        <section className="card">
          <h3>Tally Export</h3>
          <p className="note">Tally Export is Phase 2.</p>
        </section>
      ) : null}
      {tab === "gst" && loading ? <section className="card">Loading GST summary…</section> : null}
      {tab === "gst" && problem ? (
        <section className="card">
          <h3>GST summary</h3>
          <p className="note">{problem}</p>
          <button className="btn" type="button" onClick={() => void load(period)}>
            Try again
          </button>
        </section>
      ) : null}
      {tab === "gst" && !loading && !problem && summary ? (
        <>
          <section className="card" style={{ marginBottom: 18 }}>
            <div className="row" style={{ alignItems: "flex-end", gap: 14 }}>
              <div className="f">
                <label>Files GST</label>
                <div className="seg">
                  {(["Monthly", "Quarterly"] as const).map((choice) => (
                    <button
                      key={choice}
                      type="button"
                      className={summary.filing === choice ? "on" : undefined}
                      onClick={() => void save(choice, caName, caEmail)}
                    >
                      {choice}
                    </button>
                  ))}
                </div>
              </div>
              <div className="f" style={{ width: 200 }}>
                <label htmlFor="gs-per">{summary.filing === "Quarterly" ? "Quarter" : "Month"}</label>
                <select
                  id="gs-per"
                  value={period ?? summary.period.key}
                  onChange={(event) => {
                    const next = event.target.value
                    setPeriod(next)
                    void load(next)
                  }}
                >
                  {summary.periods.map((item) => (
                    <option key={item.key} value={item.key}>
                      {item.name}
                    </option>
                  ))}
                </select>
              </div>
              <div className="f" style={{ width: 160 }}>
                <label htmlFor="gs-ca">Accountant / CA</label>
                <input
                  id="gs-ca"
                  value={caName}
                  placeholder="Name"
                  onChange={(event) => setCaName(event.target.value)}
                  onBlur={() => void save(summary.filing, caName, caEmail, period)}
                />
              </div>
              <div className="f" style={{ width: 190 }}>
                <label htmlFor="gs-cae">CA email</label>
                <input
                  id="gs-cae"
                  type="email"
                  value={caEmail}
                  placeholder="ca@email.com"
                  onChange={(event) => setCaEmail(event.target.value)}
                  onBlur={() => void save(summary.filing, caName, caEmail, period)}
                />
              </div>
            </div>
            <p className="note" style={{ margin: "10px 0 0" }}>
              Your CA files the returns from this summary.
              {summary.period.open ? ` This ${openWord} is still running; figures are up to today.` : ""}
            </p>
            {notice ? <p className="note dn">{notice}</p> : null}
          </section>

          <div className="gtiles">
            <section className="card gtile">
              <div className="gh">
                <span className="gtag">GSTR-1</span>
                <div>
                  <b>Sales details</b>
                  <small>
                    due {summary.gstr1.due_label} ·{" "}
                    <span className={summary.gstr1.overdue ? "dn" : undefined}>{summary.gstr1.when}</span>
                  </small>
                </div>
              </div>
              <GstLine
                label={`Business bills (B2B) · ${summary.gstr1.b2b_count}`}
                value={`${rupees(summary.gstr1.b2b_taxable)} + GST ${rupees(summary.gstr1.b2b_gst)}`}
              />
              <GstLine
                label={`Retail bills (B2C) · ${summary.gstr1.b2c_count}`}
                value={`${rupees(summary.gstr1.b2c_taxable)} + GST ${rupees(summary.gstr1.b2c_gst)}`}
              />
              <GstLine label="Tyre and service codes (HSN)" value={String(summary.gstr1.hsn_count)} />
              <GstLine label="Bill numbers used" value={`${summary.gstr1.bills_used} · none cancelled`} />
              <GstLine
                label="Total sales"
                value={`${rupees(summary.gstr1.taxable)} + GST ${rupees(summary.gstr1.gst)}`}
                strong
              />
            </section>
            <section className="card gtile">
              <div className="gh">
                <span className="gtag">GSTR-3B</span>
                <div>
                  <b>Tax to pay</b>
                  <small>
                    due {summary.gstr3b.due_label} ·{" "}
                    <span className={summary.gstr3b.overdue ? "dn" : undefined}>{summary.gstr3b.when}</span>
                  </small>
                </div>
              </div>
              <GstLine label="GST collected on sales" value={rupees(summary.gstr3b.collected)} />
              <GstLine
                label="Less: net claimable ITC"
                value={
                  Number(summary.gstr3b.purchases) < 0
                    ? rupees(summary.gstr3b.purchases)
                    : `− ${rupees(summary.gstr3b.purchases)}`
                }
              />
              <div className="gbig">
                <span>{summary.gstr3b.credit ? "Credit carried forward" : "Net GST to pay"}</span>
                <b>{rupees(String(Math.abs(Number(summary.gstr3b.net))))}</b>
                <small>
                  CGST {rupees(summary.gstr3b.cgst)} · SGST {rupees(summary.gstr3b.sgst)} · IGST {rupees(summary.gstr3b.igst)}
                </small>
              </div>
              {summary.gstr3b.pmt_paid !== null ? (
                <>
                  <GstLine label="Less: already paid monthly (PMT-06)" value={`− ${rupees(summary.gstr3b.pmt_paid)}`} />
                  <GstLine label="Balance to pay with GSTR-3B" value={rupees(summary.gstr3b.balance ?? "0")} strong />
                </>
              ) : null}
            </section>
            {summary.filing === "Quarterly" ? (
              <section className="card gtile">
                <div className="gh">
                  <span className="gtag">PMT-06</span>
                  <div>
                    <b>Monthly tax payment</b>
                    <small>first two months of the quarter</small>
                  </div>
                </div>
                {summary.pmt06.map((row) => (
                  <GstLine
                    key={row.period}
                    label={row.amount === null ? row.period : `${row.period} · due ${row.due_label} · ${row.when}`}
                    value={row.amount === null ? "not started" : rupees(row.amount)}
                  />
                ))}
                <p className="note" style={{ margin: "8px 0 0" }}>
                  The third month is paid with the quarterly GSTR-3B.
                </p>
              </section>
            ) : null}
          </div>

          <h2 className="sec" style={{ marginTop: 22 }}>
            Details for the CA <small>{summary.period.name}</small>
          </h2>

          <section className="card" style={{ marginTop: 16 }}>
            <h3>
              Business sales (B2B){" "}
              <small>
                {summary.b2b_count > 15
                  ? `bill by bill, with the buyer’s GSTIN · first 15 shown, all ${summary.b2b_count} bills in this period`
                  : "bill by bill, with the buyer’s GSTIN"}
              </small>
            </h3>
            <div className="tw">
              <table>
                <thead>
                  <tr>
                    <th>Bill</th>
                    <th>Date</th>
                    <th>Buyer</th>
                    <th>GSTIN</th>
                    <th className="n">Taxable</th>
                    <th className="n">GST</th>
                    <th className="n">CGST</th>
                    <th className="n">SGST</th>
                    <th className="n">IGST</th>
                  </tr>
                </thead>
                <tbody>
                  {b2bShown.length === 0 ? (
                    <tr>
                      <td colSpan={9} className="empty">
                        None in this period.
                      </td>
                    </tr>
                  ) : (
                    b2bShown.map((row) => (
                      <tr key={row.number}>
                        <td>{row.number}</td>
                        <td>{row.date_label}</td>
                        <td>{row.buyer}</td>
                        <td>{row.gstin}</td>
                        <td className="n">{rupees(row.taxable)}</td>
                        <td className="n">{row.rates}</td>
                        <td className="n">{taxCell(row.cgst)}</td>
                        <td className="n">{taxCell(row.sgst)}</td>
                        <td className="n">{taxCell(row.igst)}</td>
                      </tr>
                    ))
                  )}
                  {summary.b2b_count > 0 ? (
                    <tr className="gtot">
                      <td colSpan={4}>
                        <b>{summary.b2b_count} bills</b>
                      </td>
                      <td className="n">
                        <b>{rupees(summary.b2b_taxable ?? summary.gstr1.b2b_taxable)}</b>
                      </td>
                      <td />
                      <td colSpan={3} className="n">
                        <b>{rupees(summary.b2b_gst ?? summary.gstr1.b2b_gst)}</b>
                      </td>
                    </tr>
                  ) : null}
                </tbody>
              </table>
            </div>
          </section>

          <div className="grid g2">
            <section className="card" style={{ marginTop: 16 }}>
              <h3>
                Retail sales (B2C) by GST rate <small>{summary.b2c_count} bills to customers without a GSTIN</small>
              </h3>
              <div className="tw">
                <table>
                  <thead>
                    <tr>
                      <th>GST rate</th>
                      <th className="n">Taxable</th>
                      <th className="n">CGST</th>
                      <th className="n">SGST</th>
                      <th className="n">Total GST</th>
                    </tr>
                  </thead>
                  <tbody>
                    {summary.b2c.length === 0 ? (
                      <tr>
                        <td colSpan={5} className="empty">
                          None in this period.
                        </td>
                      </tr>
                    ) : (
                      summary.b2c.map((row) => (
                        <tr key={row.rate}>
                          <td>
                            <b>{Number(row.rate)}%</b>
                          </td>
                          <td className="n">{rupees(row.taxable)}</td>
                          <td className="n">{rupees(row.cgst)}</td>
                          <td className="n">{rupees(row.sgst)}</td>
                          <td className="n">{rupees(row.gst)}</td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </section>
            <section className="card" style={{ marginTop: 16 }}>
              <h3>
                Bills issued <small>every bill number used</small>
              </h3>
              <div className="tw">
                <table>
                  <thead>
                    <tr>
                      <th>Bills</th>
                      <th>From</th>
                      <th>To</th>
                      <th className="n">Count</th>
                      <th className="n">Cancelled</th>
                    </tr>
                  </thead>
                  <tbody>
                    {summary.series.length === 0 ? (
                      <tr>
                        <td colSpan={5} className="empty">
                          None in this period.
                        </td>
                      </tr>
                    ) : (
                      summary.series.map((row) => (
                        <tr key={`${row.kind}-${row.series}`}>
                          <td>{row.kind}s</td>
                          <td style={{ whiteSpace: "nowrap" }}>{row.first}</td>
                          <td style={{ whiteSpace: "nowrap" }}>{row.last}</td>
                          <td className="n">{row.count}</td>
                          <td className="n">{row.cancelled}</td>
                        </tr>
                      ))
                    )}
                  </tbody>
                </table>
              </div>
            </section>
          </div>

          <section className="card" style={{ marginTop: 16 }}>
            <h3>
              HSN summary <small>all sales by tyre and service code</small>
            </h3>
            <div className="tw">
              <table>
                <thead>
                  <tr>
                    <th>HSN / SAC</th>
                    <th>Description</th>
                    <th>Unit</th>
                    <th className="n">Quantity</th>
                    <th className="n">Taxable</th>
                    <th className="n">GST rate</th>
                    <th className="n">Tax</th>
                  </tr>
                </thead>
                <tbody>
                  {summary.hsn.length === 0 ? (
                    <tr>
                      <td colSpan={7} className="empty">
                        None in this period.
                      </td>
                    </tr>
                  ) : (
                    summary.hsn.map((row) => (
                      <tr key={`${row.hsn}-${row.rate}`}>
                        <td>
                          <b>{row.hsn}</b>
                        </td>
                        <td>{row.description}</td>
                        <td>{row.unit}</td>
                        <td className="n">{row.quantity}</td>
                        <td className="n">{rupees(row.taxable)}</td>
                        <td className="n">{Number(row.rate)}%</td>
                        <td className="n">{rupees(row.tax)}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </section>

          <section className="card" style={{ marginTop: 16 }}>
            <h3>
              Purchases: GST you can claim back{" "}
              <small>input tax credit; your CA checks it against the government’s supplier statement (GSTR-2B)</small>
            </h3>
            <div className="tw">
              <table>
                <thead>
                  <tr>
                    <th>Supplier</th>
                    <th>GSTIN</th>
                    <th className="n">Invoices</th>
                    <th className="n">Taxable</th>
                    <th className="n">GST paid</th>
                  </tr>
                </thead>
                <tbody>
                  {summary.itc.length === 0 ? (
                    <tr>
                      <td colSpan={5} className="empty">
                        None in this period.
                      </td>
                    </tr>
                  ) : (
                    summary.itc.map((row) => (
                      <tr key={`${row.supplier}-${row.claimable ? "claim" : "hold"}-${row.gstin}`}>
                        <td>{row.supplier}</td>
                        <td>
                          {row.gstin_missing || !row.claimable ? (
                            <span className="pill p-red">GSTIN missing · cannot claim</span>
                          ) : (
                            row.gstin
                          )}
                        </td>
                        <td className="n">{row.count}</td>
                        <td className="n">{rupees(row.taxable)}</td>
                        <td className="n">{rupees(row.gst)}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
            {summary.credit_notes.length === 0 ? (
              <p className="note" style={{ margin: "10px 0 0" }}>
                No supplier credit notes with GST in this period.
              </p>
            ) : (
              <div className="tw" style={{ marginTop: 12 }}>
                <table>
                  <thead>
                    <tr>
                      <th>Credit note</th>
                      <th>Supplier</th>
                      <th>Reason</th>
                      <th className="n">GST</th>
                      <th>ITC</th>
                    </tr>
                  </thead>
                  <tbody>
                    {summary.credit_notes.map((row) => (
                      <tr key={row.id}>
                        <td>{row.reference}</td>
                        <td>{row.supplier}</td>
                        <td>{row.reason}</td>
                        <td className="n">{rupees(row.gst)}</td>
                        <td>{row.detail}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
            <div style={{ marginTop: 12 }}>
              <GstLine label="Eligible purchase ITC" value={rupees(summary.itc_breakdown.eligible_purchase_gst)} />
              <GstLine label="Non-claimable purchase GST" value={rupees(summary.itc_breakdown.non_claimable_gst)} />
              <GstLine
                label="Supplier credit-note ITC reversals"
                value={`− ${rupees(summary.itc_breakdown.credit_note_reversals)}`}
              />
              <GstLine label="Net claimable ITC" value={rupees(summary.itc_breakdown.net_claimable_itc)} strong />
            </div>
            <p className="note" style={{ margin: "8px 0 0" }}>
              Net claimable ITC is the GSTR-3B purchase figure. Non-claimable purchase GST stays visible and is not deducted.
            </p>
            {summary.itc_breakdown.warnings.map((warning) => (
              <p className="note dn" key={warning}>
                {warning}
              </p>
            ))}
          </section>

          <section className="card" style={{ marginTop: 16 }}>
            <h3>
              Net GST payable <small>a negative figure is credit carried forward</small>
            </h3>
            <div className="tw">
              <table>
                <thead>
                  <tr>
                    <th />
                    <th className="n">CGST</th>
                    <th className="n">SGST</th>
                    <th className="n">IGST</th>
                    <th className="n">Total</th>
                  </tr>
                </thead>
                <tbody>
                  <tr>
                    <td>GST collected on sales</td>
                    <td className="n">{rupees(summary.net.collected_cgst)}</td>
                    <td className="n">{rupees(summary.net.collected_sgst)}</td>
                    <td className="n">{rupees(summary.net.collected_igst)}</td>
                    <td className="n">{rupees(summary.net.collected)}</td>
                  </tr>
                  <tr>
                    <td>Less: net claimable ITC</td>
                    <td className="n">{rupees(summary.net.purchase_cgst)}</td>
                    <td className="n">{rupees(summary.net.purchase_sgst)}</td>
                    <td className="n">{rupees(summary.net.purchase_igst)}</td>
                    <td className="n">{rupees(summary.net.purchases)}</td>
                  </tr>
                  <tr className="gtot">
                    <td>
                      <b>Payable</b>
                    </td>
                    <td className="n">{rupees(summary.net.payable_cgst)}</td>
                    <td className="n">{rupees(summary.net.payable_sgst)}</td>
                    <td className="n">{rupees(summary.net.payable_igst)}</td>
                    <td className="n">
                      <b>{rupees(summary.net.payable)}</b>
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </section>
        </>
      ) : null}
    </div>
  )
}

function GstLine({ label, value, strong = false }: { label: string; value: string; strong?: boolean }) {
  return (
    <div className={strong ? "gl s" : "gl"}>
      <span>{label}</span>
      <b>{value}</b>
    </div>
  )
}
